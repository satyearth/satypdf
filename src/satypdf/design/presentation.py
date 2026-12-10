"""Shared conversion and validation of saved display-output payloads."""

import base64
import binascii
import json
import re
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from typing import Any

from PIL import Image, UnidentifiedImageError

from satypdf.design.html import parse_saved_html
from satypdf.design.markdown import (
    MarkdownBlock,
    parse_markdown,
    promote_document_title,
)
from satypdf.design.outputs import OutputBlock, output_representations
from satypdf.design.svg import render_svg_png
from satypdf.errors import UnsupportedMathError, UnsupportedOutputError
from satypdf.extraction import ExtractedNotebook, NotebookCell

ANSI_FORMATTING = re.compile(
    r"\x1b(?:\[[0-9;:]*[mABCDEFGHJKSTf]|\[\?25[hl]|[78]"
    r"|\]8;[^\x07\x1b]*(?:\x07|\x1b\\))"
)
INVALID_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
MAX_RASTER_PIXELS = 80_000_000
MAX_ENCODED_IMAGE_CHARS = 96 * 1024 * 1024
RASTER_FORMATS = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/gif": "GIF",
    "image/webp": "WEBP",
    "image/bmp": "BMP",
    "image/tiff": "TIFF",
}


@contextmanager
def content_location(cell: int, output: int | None = None) -> Iterator[None]:
    try:
        yield
    except (UnsupportedOutputError, UnsupportedMathError) as exc:
        location = f"Cell {cell}" + (f", saved output {output}" if output is not None else "")
        raise type(exc)(f"{location}: {exc}") from exc


def renderable_text(text: str) -> str:
    if match := INVALID_TEXT.search(text):
        raise UnsupportedOutputError(
            f"Saved text contains unsupported control character U+{ord(match[0]):04X}."
        )
    return text


def table_bands(rows: list[list[str]], *, limit: int = 8) -> Iterator[list[list[str]]]:
    """Keep wide tables readable by carrying the first column into each band."""
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise UnsupportedOutputError("Saved table has empty or inconsistent rows.")
    for start in range(1, max(2, len(rows[0])), limit - 1):
        yield [[row[0], *row[start:start + limit - 1]] for row in rows]


def table_alignment_bands(
    alignments: tuple[str | None, ...] | None,
    column_count: int,
    *,
    limit: int = 8,
) -> list[tuple[str | None, ...] | None]:
    """Slice explicit column alignments identically to `table_bands`."""
    if alignments is None:
        return [None for _ in range(1, max(2, column_count), limit - 1)]
    return [
        (alignments[0], *alignments[start : start + limit - 1])
        for start in range(1, max(2, column_count), limit - 1)
    ]


def table_column_alignments(
    rows: list[list[str]],
    *,
    header_rows: int = 1,
    explicit: tuple[str | None, ...] | None = None,
) -> tuple[str, ...]:
    """Determine header/column alignment so headers align with numeric columns."""
    column_count = len(rows[0])
    body = rows[header_rows:]
    resolved: list[str] = []
    for col in range(column_count):
        if explicit and col < len(explicit) and explicit[col] in {"left", "center", "right"}:
            resolved.append(str(explicit[col]))
            continue
        values = [str(row[col]).strip() for row in body if str(row[col]).strip()]
        if values and all(is_numeric(value) for value in values):
            resolved.append("right")
        else:
            resolved.append("left")
    return tuple(resolved)


def table_column_widths(
    rows: list[list[str]],
    total_width: float,
    *,
    header_rows: int = 1,
    min_width: float = 40.0,
) -> list[float]:
    """Allocate proportional column widths based on header and body content lengths."""
    column_count = len(rows[0])
    if column_count == 1:
        return [total_width]
    floor = min(min_width, total_width / column_count)
    sample = rows[: min(len(rows), header_rows + 120)]
    weights: list[float] = []
    for col in range(column_count):
        header_len = max(
            (
                max((len(line) for line in str(row[col]).splitlines()), default=0)
                for row in sample[:header_rows]
            ),
            default=4,
        )
        body_lengths = sorted(
            max((len(line) for line in str(row[col]).splitlines()), default=0)
            for row in sample[header_rows:]
        )
        if body_lengths:
            p90 = body_lengths[min(len(body_lengths) - 1, int(len(body_lengths) * 0.9))]
            effective = max(header_len * 0.95, min(p90, 38) + max(0, p90 - 38) * 0.25)
        else:
            effective = float(header_len)
        weights.append(max(4.0, effective) ** 0.78)

    widths = [floor] * column_count
    remaining = max(0.0, total_width - floor * column_count)
    total_weight = sum(weights) or float(column_count)
    for col, weight in enumerate(weights):
        widths[col] += remaining * (weight / total_weight)
    return widths


def document_markdown(
    notebook: ExtractedNotebook,
) -> tuple[str, bool, dict[int, list[MarkdownBlock]]]:
    title = notebook.title or notebook.path.stem
    markdown = {}
    promoted = False
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type == "markdown":
            blocks = parse_markdown(cell.source)
            if not promoted:
                promoted = promote_document_title(blocks, title)
            markdown[index] = blocks
    return title, promoted, markdown


def is_numeric(value: str) -> bool:
    return bool(
        re.fullmatch(
            r"[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?%?",
            value.strip().translate(str.maketrans("", "", "$€£")),
        )
    )


def stored_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(part, str) for part in value):
        return "".join(value)
    raise UnsupportedOutputError(
        f"Expected saved text output, got {type(value).__name__}."
    )


def prepare_output(output: dict[str, Any]) -> OutputBlock:
    """Try saved alternatives without substituting a chart's plain-text repr."""
    return _prepare_representations(output_representations(output), output)


def _prepare_representations(
    candidates: Iterator[OutputBlock], output: dict[str, Any],
) -> OutputBlock:
    failures: list[tuple[str, UnsupportedOutputError]] = []
    require_image = False
    for candidate in candidates:
        if require_image and candidate.kind != "image":
            continue
        try:
            selected = resolve_output(candidate, output)
        except UnsupportedOutputError as exc:
            failures.append((candidate.label, exc))
            require_image |= candidate.kind == "image"
        else:
            if failures:
                rejected = ", ".join(label for label, _ in failures)
                warnings.warn(
                    f"Saved {rejected} could not be rendered. Using saved {selected.label}.",
                    RuntimeWarning,
                    stacklevel=3,
                )
            return selected
    if failures:
        raise failures[0][1]
    raise UnsupportedOutputError("No usable saved output representation was provided.")


def resolve_output(block: OutputBlock, _output: dict[str, Any]) -> OutputBlock:
    """Prepare a supported representation or fail rather than omit content."""
    if block.kind == "image":
        mime = block.label
        if mime == "image/svg+xml":
            return OutputBlock("image", render_svg_png(stored_text(block.content)), mime)
        image_bytes = decode_image(stored_text(block.content), mime)
        try:
            # Do not let a mislabeled MIME payload invoke another image plugin.
            with Image.open(BytesIO(image_bytes), formats=[RASTER_FORMATS[mime]]) as image:
                if image.width * image.height > MAX_RASTER_PIXELS:
                    raise UnsupportedOutputError(f"Saved {mime} exceeds the supported pixel count.")
                if getattr(image, "n_frames", 1) > 1:
                    raise UnsupportedOutputError(
                        f"Animated {mime} output has {image.n_frames} saved frames; "
                        "animated output is not supported in static documents."
                    )
                image.load()
                if image.format in {"PNG", "JPEG"}:
                    return OutputBlock("image", image_bytes, block.label)
                frame = image.convert("RGBA")
                buffer = BytesIO()
                profile = image.info.get("icc_profile")
                frame.save(buffer, format="PNG", icc_profile=profile)
                return OutputBlock("image", buffer.getvalue(), block.label)
        except UnsupportedOutputError:
            raise
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise UnsupportedOutputError(
                f"Cannot decode saved {mime} image output: {exc}"
            ) from exc

    if block.kind == "html":
        html = parse_saved_html(stored_text(block.content))
        if isinstance(html, list):
            if len(html) == 1:
                return OutputBlock("table", html[0], block.label)
            return OutputBlock("tables", html, block.label)
        if html:
            return OutputBlock("text", renderable_text(html), block.label)
        raise UnsupportedOutputError("Saved HTML does not contain a renderable representation.")
    if block.kind == "markdown":
        return OutputBlock("markdown", renderable_text(stored_text(block.content)), block.label)
    if block.kind == "math":
        return OutputBlock("math", renderable_text(stored_text(block.content)), block.label)
    if block.kind == "json":
        return OutputBlock(
            "json",
            renderable_text(json.dumps(block.content, ensure_ascii=False, indent=2)),
            block.label,
        )
    if block.kind in {"text", "warning", "error"}:
        return OutputBlock(
            block.kind,
            renderable_text(
                ANSI_FORMATTING.sub("", stored_text(block.content))
                .replace("\r\n", "\n").replace("\r", "\n").replace("\b", "\n")
            ),
            block.label,
        )
    return block


def attachment_image(cell: NotebookCell, name: str) -> bytes:
    bundle = cell.attachments.get(name)
    if bundle is None:
        raise UnsupportedOutputError(f"Markdown image attachment {name!r} is unavailable.")
    candidates = (
        OutputBlock("image", bundle[mime], mime)
        for mime in (*RASTER_FORMATS, "image/svg+xml")
        if mime in bundle
    )
    return _prepare_representations(candidates, {}).content


def decode_image(payload: str, mime: str) -> bytes:
    if len(payload) > MAX_ENCODED_IMAGE_CHARS:
        raise UnsupportedOutputError(f"Saved {mime} exceeds the supported encoded byte count.")
    if payload.startswith("data:"):
        header, separator, encoded = payload.partition(",")
        if not separator or ";base64" not in header:
            raise UnsupportedOutputError("Saved image data URI is not base64 encoded.")
        payload = encoded
    try:
        return base64.b64decode("".join(payload.split()), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UnsupportedOutputError(
            f"Saved {mime} image data is not valid base64."
        ) from exc
