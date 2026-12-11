"""Notebook frontend clues available inside the current local Python kernel."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from satypdf.errors import NotebookNotFoundError
from satypdf.hosted import hosted_platform

VSCODE_LOCAL_CELL = re.compile(r"[W-Za-fz][0-6]+sZmlsZQ(?:==)?")
JUPYTER_CELL_ID = re.compile(r"[-_a-zA-Z0-9]{1,64}")


@dataclass(frozen=True)
class KernelContext:
    platform: str
    launch_hint: str | None
    editor_path: Path | None
    cell_id: str | None


def kernel_context(shell: object, environ: Mapping[str, str]) -> KernelContext | None:
    kernel = getattr(shell, "kernel", None)
    if kernel is None:
        return None
    cell_id = _executing_cell_id(kernel)
    namespace = getattr(shell, "user_ns", None)
    editor_hint = namespace.get("__vsc_ipynb_file__") if isinstance(namespace, Mapping) else None
    session_hint = environ.get("JPY_SESSION_NAME")
    if (platform := hosted_platform(shell, environ)) is not None:
        return KernelContext(platform, None, None, None)
    if editor_hint is not None or (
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

    return KernelContext(
        platform,
        editor_hint if platform == "VS Code Jupyter" else session_hint,
        editor_path,
        cell_id if isinstance(cell_id, str) and JUPYTER_CELL_ID.fullmatch(cell_id) else None,
    )


def _executing_cell_id(kernel: object) -> object:
    get_parent = getattr(kernel, "get_parent", None)
    parent = get_parent("shell") if callable(get_parent) else None
    if not isinstance(parent, Mapping):
        return None
    header = parent.get("header")
    metadata = parent.get("metadata")
    if (
        isinstance(header, Mapping) and header.get("msg_type") == "execute_request"
        and isinstance(metadata, Mapping)
    ):
        return metadata.get("cellId") or metadata.get("cell_id")
    return None


def _vscode_path(value: str) -> Path:
    # VS Code encodes the original URI scheme in the cell fragment.
    # The encoded value accepted here is the scheme 'file'.
    try:
        uri = urlsplit(value)
        name = unquote(uri.path, errors="strict")
    except ValueError as exc:
        raise NotebookNotFoundError("VS Code provided an invalid local notebook URI.") from exc
    if uri.netloc or uri.query or not VSCODE_LOCAL_CELL.fullmatch(unquote(uri.fragment)):
        raise NotebookNotFoundError(
            "VS Code did not provide a local saved notebook URI. Save a local copy or set "
            "SATYPDF_NOTEBOOK_PATH to an accessible .ipynb file."
        )
    if os.name == "nt" and re.match(r"^/[A-Za-z]:/", name):
        name = name[1:]
    path = Path(name)
    if not path.is_absolute() or path.suffix.lower() != ".ipynb":
        raise NotebookNotFoundError("Save and name the VS Code notebook before exporting.")
    return path
