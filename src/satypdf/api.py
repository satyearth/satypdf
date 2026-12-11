"""Public export API."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from satypdf.arguments import ExportFormat, parse_export_argument, validate_local_path
from satypdf.detection import NotebookSource, discover_notebook
from satypdf.errors import ExportDestinationError
from satypdf.extraction import extract_notebook, extract_snapshot
from satypdf.feedback import notebook_result
from satypdf.publication import publish_document
from satypdf.render.docx import render_docx
from satypdf.render.pdf import render_pdf


def export(destination: str | None = None, /) -> Path:
    """Export the active saved notebook to PDF or editable DOCX."""
    with ExitStack() as stack:
        source = discover_notebook(stack=stack)
        return _export_saved(source, destination)


def _export_saved(source: NotebookSource, destination: str | None) -> Path:
    request = parse_export_argument(destination, source.path, default_directory=source.default_output)
    target = request.output_path
    try:
        parent = target.parent.resolve()
    except (OSError, RuntimeError) as exc:
        raise ExportDestinationError(f"Could not resolve export destination {target}: {exc}") from exc
    validate_local_path(parent)
    destination_path = parent / target.name
    if destination_path.exists() or destination_path.is_symlink():
        raise ExportDestinationError(f"{target} already exists. Choose a new filename and try again.")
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
            publish_document(staged, destination_path)
    except FileExistsError as exc:
        raise ExportDestinationError(
            f"{target} already exists. Choose a new filename and try again."
        ) from exc
    except OSError as exc:
        raise ExportDestinationError(
            f"Could not write {target}. Choose a writable folder and try again."
        ) from exc
    return notebook_result(target, destination_path, source.platform, source.link_from)

