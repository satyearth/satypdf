"""Notebook frontend clues available inside the current local Python kernel."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from nbformat import NotebookNode

from satypdf.errors import NotebookNotFoundError, NotebookUnsavedError
from satypdf.extraction import EXPORT_CELL_TAG, is_export_only

VSCODE_LOCAL_CELL = re.compile(r"[W-Za-fz][0-6]+sZmlsZQ(?:==)?")
JUPYTER_CELL_ID = re.compile(r"[-_a-zA-Z0-9]{1,64}")


@dataclass(frozen=True)
class KernelContext:
    platform: str
    launch_hint: str | None
    editor_path: Path | None
    cell_id: str | None
    executing_code: str | None
    previous_execution: tuple[int, str] | None


def kernel_context(shell: object, environ: Mapping[str, str]) -> KernelContext | None:
    kernel = getattr(shell, "kernel", None)
    if kernel is None:
        return None
    get_parent = getattr(kernel, "get_parent", None)
    parent = get_parent("shell") if callable(get_parent) else {}
    if parent.get("header", {}).get("msg_type") != "execute_request":
        parent = {}
    content = parent.get("content", {})
    cell_id = parent.get("metadata", {}).get("cellId")
    editor_hint = shell.user_ns.get("__vsc_ipynb_file__")
    session_hint = environ.get("JPY_SESSION_NAME")
    module = type(shell).__module__

    if module.startswith("google.colab.") or "COLAB_RELEASE_TAG" in environ:
        platform = "Google Colab"
    elif "KAGGLE_KERNEL_RUN_TYPE" in environ:
        platform = "Kaggle"
    elif editor_hint is not None or (
        isinstance(cell_id, str) and cell_id.startswith("vscode-notebook-cell:")
    ):
        platform = "VS Code Jupyter"
    elif session_hint is not None:
        platform = "Jupyter"
    else:
        platform = "This notebook kernel"

    editor_path = None
    if (
        platform == "VS Code Jupyter"
        and isinstance(cell_id, str)
        and cell_id.startswith("vscode-notebook-cell:")
    ):
        editor_path = _vscode_path(cell_id)

    code = content.get("code")
    return KernelContext(
        platform,
        editor_hint if platform == "VS Code Jupyter" else session_hint,
        editor_path,
        cell_id if isinstance(cell_id, str) and JUPYTER_CELL_ID.fullmatch(cell_id) else None,
        code if isinstance(code, str) else None,
        _last_execution(shell) if content.get("store_history") else None,
    )


def _vscode_path(value: str) -> Path:
    # VS Code encodes the original URI scheme in the cell fragment.
    # The encoded value accepted here is the scheme 'file'.
    uri = urlsplit(value)
    if uri.netloc or uri.query or not VSCODE_LOCAL_CELL.fullmatch(unquote(uri.fragment)):
        raise NotebookNotFoundError(
            "VS Code did not provide a local saved notebook URI. Save a local copy or set "
            "SATYPDF_NOTEBOOK_PATH to an accessible .ipynb file."
        )
    name = unquote(uri.path, errors="strict")
    if os.name == "nt" and re.match(r"^/[A-Za-z]:/", name):
        name = name[1:]
    path = Path(name)
    if not path.is_absolute() or path.suffix.lower() != ".ipynb":
        raise NotebookNotFoundError("Save and name the VS Code notebook before exporting.")
    return path


def _last_execution(shell: object) -> tuple[int, str] | None:
    history_manager = getattr(shell, "history_manager", None)
    history = getattr(history_manager, "input_hist_raw", ())
    current = getattr(shell, "execution_count", 0)
    if not isinstance(current, int):
        return None
    for index in range(min(len(history), current) - 1, 0, -1):
        source = history[index]
        if isinstance(source, str) and source.strip() and not is_export_only(source):
            return index, source
    return None


def verify_snapshot(notebook: NotebookNode, context: KernelContext) -> None:
    """Reject definite differences between the kernel request and the saved copy."""
    if context.executing_code is None:
        return
    candidates = [cell for cell in notebook.cells if cell.cell_type == "code"]
    if context.cell_id is not None:
        candidates = [cell for cell in candidates if cell.get("id") == context.cell_id]
    if not any(_normalize(cell.source) == _normalize(context.executing_code) for cell in candidates):
        raise NotebookUnsavedError(
            f"The running export cell does not match the saved {context.platform} notebook. "
            "Save the active notebook and retry. If the notebook was renamed or this kernel "
            "is shared, restart it or set SATYPDF_NOTEBOOK_PATH to the intended saved copy."
        )

    if context.previous_execution is not None:
        count, source = context.previous_execution
        if not any(
            cell.get("execution_count") == count and _normalize(cell.source) == _normalize(source)
            for cell in notebook.cells if cell.cell_type == "code"
        ):
            # Explicitly excluded cells can be run without contributing content.
            if any(
                EXPORT_CELL_TAG in cell.get("metadata", {}).get("tags", ())
                and _normalize(cell.source) == _normalize(source)
                for cell in notebook.cells if cell.cell_type == "code"
            ):
                return
            raise NotebookUnsavedError(
                f"Kernel execution {count} is absent from the saved notebook. "
                "Save the notebook with its outputs and retry. If this kernel is shared, "
                "use a dedicated kernel or explicitly select the saved copy."
            )


def _normalize(code: str) -> str:
    return code.replace("\r\n", "\n").rstrip("\n")
