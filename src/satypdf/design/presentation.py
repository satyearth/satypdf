"""Shared conversion and validation of saved display-output payloads."""

import base64
import binascii
import json
import re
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
from satypdf.design.outputs import OutputBlock
from satypdf.design.svg import render_svg_png
from satypdf.errors import UnsupportedMathError, UnsupportedOutputError
from satypdf.extraction import ExtractedNotebook, NotebookCell

ANSI_FORMATTING = re.compile(r"\x1b(?:\[[0-9;:]*m|\]8;[^\x07\x1b]*(?:\x07|\x1b\\))")
INVALID_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
MAX_RASTER_PIXELS = 80_000_000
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


def resolve_output(block: OutputBlock, output: dict[str, Any]) -> OutputBlock:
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
        data = output.get("data", {})
        html = parse_saved_html(stored_text(block.content))
        if isinstance(html, list):
            if len(html) == 1:
                return OutputBlock("table", html[0], block.label)
            return OutputBlock("tables", html, block.label)
        if html:
            return OutputBlock("text", renderable_text(html), block.label)
        if "text/plain" not in data:
            raise UnsupportedOutputError("Saved HTML does not contain a renderable representation.")
        return resolve_output(OutputBlock("text", data["text/plain"], "text/plain"), output)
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
                ANSI_FORMATTING.sub("", stored_text(block.content)).replace("\r\n", "\n").replace(
                    "\r", "\n"
                )
            ),
            block.label,
        )
    return block


def attachment_image(cell: NotebookCell, name: str) -> bytes:
    bundle = cell.attachments.get(name)
    if bundle is None:
        raise UnsupportedOutputError(f"Markdown image attachment {name!r} is unavailable.")
    for mime in (
        "image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "image/tiff",
        "image/svg+xml",
    ):
        if mime in bundle:
            return resolve_output(OutputBlock("image", bundle[mime], mime), {}).content
    raise UnsupportedOutputError(f"Markdown attachment {name!r} has no supported image.")


def decode_image(payload: str, mime: str) -> bytes:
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
