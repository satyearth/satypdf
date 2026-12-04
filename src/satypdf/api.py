"""Public export API."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from satypdf.arguments import ExportFormat, parse_export_argument, validate_local_path
from satypdf.detection import discover_notebook
from satypdf.errors import ExportDestinationError
from satypdf.extraction import extract_notebook, extract_snapshot
from satypdf.render.docx import render_docx
from satypdf.render.pdf import render_pdf


def export(destination: str | None = None, /) -> Path:
    """Export the active saved notebook to PDF or editable DOCX."""
    source = discover_notebook()
    request = parse_export_argument(destination, source.path)
    target = request.output_path
    try:
        parent = target.parent.resolve()
    except (OSError, RuntimeError) as exc:
        raise ExportDestinationError(f"Could not resolve export destination {target}: {exc}") from exc
    validate_local_path(parent)
    destination_path = parent / target.name
    if destination_path.exists() or destination_path.is_symlink():
        raise ExportDestinationError(f"Export destination already exists: {target}")
    notebook = (
        extract_notebook(source.path)
        if source.snapshot is None
        else extract_snapshot(source.path, source.snapshot)
    )
    renderer = render_pdf if request.format == ExportFormat.PDF else render_docx
    try:
        staging_parent = next(path for path in (parent, *parent.parents) if path.exists())
        with TemporaryDirectory(prefix=".satypdf-", dir=staging_parent) as directory:
            staged = renderer(notebook, Path(directory) / target.name)
            parent.mkdir(parents=True, exist_ok=True)
            # Windows rename and POSIX hard-link creation both reject an
            # existing destination, including one created during rendering.
            if os.name == "nt":
                staged.rename(destination_path)
            else:
                destination_path.hardlink_to(staged)
    except FileExistsError as exc:
        raise ExportDestinationError(f"Export destination already exists: {target}") from exc
    except OSError as exc:
        raise ExportDestinationError(f"Could not write export destination {target}: {exc}") from exc
    return target

