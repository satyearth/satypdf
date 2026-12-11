"""Parsing and normalization of public export arguments."""

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PureWindowsPath

from satypdf.errors import UnsupportedFormatError

WINDOWS_DEVICE_NAME = re.compile(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]", re.IGNORECASE)


class ExportFormat(str, Enum):
    PDF = "pdf"
    DOCX = "docx"


@dataclass(frozen=True)
class ExportRequest:
    format: ExportFormat
    output_path: Path


def parse_export_argument(
    argument: str | None,
    notebook_path: str | Path,
    *,
    default_directory: Path | None = None,
) -> ExportRequest:
    """Return a normalized format and output path for an export argument."""
    source = Path(notebook_path).expanduser()
    if source.suffix.lower() != ".ipynb":
        raise UnsupportedFormatError(
            f"Notebook source must have an .ipynb extension: {source}"
        )

    if argument is None:
        format_ = ExportFormat.PDF
    elif not isinstance(argument, str):
        raise UnsupportedFormatError("Export destination must be a filename or format string.")
    elif argument.lower() in {"pdf", "docs"}:
        format_ = _format_from_name(argument)
    else:
        output_path = Path(argument).expanduser()
        suffix = output_path.suffix.lower()
        if suffix not in {".pdf", ".docs", ".docx"}:
            raise UnsupportedFormatError(
                "Use satypdf.export() for PDF, satypdf.export(\"docs\") for Word, "
                "or enter a filename ending in .pdf, .docs, or .docx."
            )
        format_ = _format_from_name(suffix.removeprefix("."))
        output_path = output_path.with_suffix(_extension_for(format_))
        validate_local_path(output_path)
        return ExportRequest(format=format_, output_path=output_path)

    directory = source.parent if default_directory is None else default_directory
    output_path = (directory / source.name).with_suffix(_extension_for(format_))
    validate_local_path(output_path)
    return ExportRequest(format=format_, output_path=output_path)


def validate_local_path(path: Path) -> None:
    """Reject network shares, device names, alternate streams and invalid names."""
    windows = PureWindowsPath(path)
    if windows.drive.startswith("\\\\") or str(path).startswith("//"):
        raise UnsupportedFormatError("Export requires a local filesystem path.")
    if windows.drive and not windows.root:
        raise UnsupportedFormatError("A drive letter must be followed by an absolute path.")
    for part in windows.parts[int(bool(windows.anchor)):]:
        if part == "..":
            continue
        if (
            WINDOWS_DEVICE_NAME.fullmatch(part.partition(".")[0].rstrip(" "))
            or part.endswith((" ", "."))
            or re.search(r'[<>:"|?*\x00-\x1f]', part)
        ):
            raise UnsupportedFormatError(f"Invalid path component: {part!r}.")


def _format_from_name(name: str) -> ExportFormat:
    normalized = name.lower().removeprefix(".")
    if normalized == "pdf":
        return ExportFormat.PDF
    if normalized in {"docs", "docx"}:
        return ExportFormat.DOCX
    raise UnsupportedFormatError(f"Unsupported export format: {name}")


def _extension_for(format_: ExportFormat) -> str:
    return f".{format_.value}"

