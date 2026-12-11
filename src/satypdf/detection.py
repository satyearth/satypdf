"""Conservative resolution of saved notebook paths."""

import os
import sys
import time
import warnings
from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from nbformat import NotebookNode

from satypdf.arguments import validate_local_path
from satypdf.errors import (
    NotebookAmbiguousError,
    NotebookNotFoundError,
    NotebookReadError,
    UnsupportedFormatError,
)
from satypdf.extraction import read_saved_notebook
from satypdf.hosted import hosted_output, select_saved_file
from satypdf.notebook_context import KernelContext, kernel_context

NOTEBOOK_PATH_ENV = "SATYPDF_NOTEBOOK_PATH"


@dataclass(frozen=True)
class NotebookSource:
    path: Path
    snapshot: NotebookNode | None = None
    platform: str | None = None
    default_output: Path | None = None
    link_from: Path | None = None


def get_ipython() -> object | None:
    """Use the shell the frontend already started, when one is available."""
    get_shell = getattr(sys.modules.get("IPython"), "get_ipython", None)
    return get_shell() if callable(get_shell) else None


def detect_notebook_path(
    path: str | Path | None = None,
    *,
    cwd: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Resolve a saved notebook without guessing among multiple candidates."""
    return discover_notebook(path, cwd=cwd, environ=environ).path


def discover_notebook(
    path: str | Path | None = None,
    *,
    cwd: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    stack: ExitStack | None = None,
) -> NotebookSource:
    environment = os.environ if environ is None else environ
    base = Path.cwd() if cwd is None else Path(cwd).expanduser()
    if path is not None:
        return NotebookSource(_validated_path(Path(path).expanduser(), base))

    shell = get_ipython()
    configured_path = environment.get(NOTEBOOK_PATH_ENV)
    if configured_path is not None:
        if not configured_path.strip():
            raise NotebookNotFoundError(
                f"{NOTEBOOK_PATH_ENV} is set but does not contain a path."
            )
        selected = _validated_path(Path(configured_path).expanduser(), base)
        # An explicit selection also works in unsupported or unsaved editors.
        try:
            context = kernel_context(shell, environment)
        except NotebookNotFoundError:
            context = None
        active_path = (context.editor_path or context.launch_hint) if context else None
        if isinstance(active_path, (str, Path)) and Path(active_path).is_absolute() and (
            Path(active_path) != selected
        ):
            warnings.warn(
                f"Exporting the explicitly selected notebook at {selected}. "
                f"The active notebook path is {active_path}.",
                RuntimeWarning,
                stacklevel=3,
            )
        platform = context.platform if context else None
        return NotebookSource(
            selected, platform=platform, default_output=hosted_output(platform),
        )

    if (context := kernel_context(shell, environment)) is not None:
        if (output := hosted_output(context.platform)) is not None:
            if stack is None:
                raise NotebookNotFoundError(
                    f"Call satypdf.export() in {context.platform} to choose a saved notebook."
                )
            selected = _validated_path(select_saved_file(context.platform, environment, stack), base)
            return NotebookSource(selected, platform=context.platform, default_output=output)
        source = _from_kernel(context, base, environment.get("JPY_SESSION_NAME"))
        previous = getattr(shell, "last_execution_result", None)
        previous_id = getattr(getattr(previous, "info", None), "cell_id", None)
        count = getattr(previous, "execution_count", None)
        if previous_id and isinstance(count, int) and any(
            cell.get("id") == previous_id and cell.cell_type == "code"
            and cell.execution_count != count for cell in source.snapshot.cells
        ):
            warnings.warn(
                "The last execution of a notebook cell differs from its saved execution count. "
                "Exporting the saved copy. Save the notebook to include newer outputs.",
                RuntimeWarning,
                stacklevel=3,
            )
        return source

    candidates = _nearby_notebooks(base)
    if not candidates:
        raise NotebookNotFoundError(
            "No saved .ipynb notebook was found. Save the notebook or set "
            f"{NOTEBOOK_PATH_ENV}."
        )
    if len(candidates) > 1:
        paths = ", ".join(str(candidate) for candidate in candidates)
        raise NotebookAmbiguousError(
            f"More than one notebook was found in {base}: {paths}. Set {NOTEBOOK_PATH_ENV}."
        )
    return NotebookSource(_validated_path(candidates[0], base))


def _from_kernel(
    context: KernelContext, base: Path, session_hint: str | None
) -> NotebookSource:
    if context.editor_path is not None:
        canonical = _validated_path(context.editor_path, base)
        snapshot = _read_active_snapshot(canonical)
        link_from = context.editor_path.parent
    else:
        hint = context.launch_hint
        if not isinstance(hint, str) or not Path(hint).is_absolute():
            raise NotebookNotFoundError(
                f"{context.platform} did not provide a reliable local notebook path. "
                f"Save the notebook and set {NOTEBOOK_PATH_ENV} to its path."
            )
        selected = Path(hint)
        if (
            context.platform == "VS Code Jupyter"
            and session_hint
            and Path(session_hint).is_absolute()
            and Path(session_hint) != selected
        ):
            raise NotebookAmbiguousError(
                f"Editor and kernel launch paths disagree. Set {NOTEBOOK_PATH_ENV} "
                "to the intended saved notebook."
            )
        validate_local_path(selected)
        if not selected.exists():
            canonical, snapshot = _renamed_notebook(selected, base, context.cell_id)
            warnings.warn(
                f"The original notebook path is missing: {selected}. Using {canonical}, "
                "identified by a matching saved cell after a rename. Check that this "
                "is the intended file.",
                RuntimeWarning,
                stacklevel=4,
            )
        else:
            canonical = _validated_path(selected, base)
            snapshot = _read_active_snapshot(canonical)
            _check_for_conflicting_identity(canonical, snapshot, context.cell_id)
        link_from = selected.parent
    return NotebookSource(canonical, snapshot, context.platform, link_from=link_from)


def _read_active_snapshot(path: Path) -> NotebookNode:
    """Retry an unreadable snapshot only if the same file is being saved."""
    def stamp() -> tuple[int, int, int] | None:
        try:
            stat = path.stat()
        except OSError:
            return None
        return stat.st_ino, stat.st_mtime_ns, stat.st_size

    before = stamp()
    try:
        return read_saved_notebook(path)[1]
    except NotebookReadError:
        for _ in range(8):
            time.sleep(0.025)
            if stamp() != before:
                return read_saved_notebook(path)[1]
        raise


def _renamed_notebook(
    original: Path, base: Path, cell_id: str | None,
) -> tuple[Path, NotebookNode]:
    match = None
    if cell_id is not None:
        for sibling in _nearby_notebooks(original.parent):
            if sibling.is_symlink():
                continue
            candidate = _validated_path(sibling, base)
            try:
                _, snapshot = read_saved_notebook(candidate)
            except NotebookReadError:
                continue
            if _has_cell_id(snapshot, cell_id):
                if match is not None:
                    raise NotebookAmbiguousError(
                        f"The notebook at {original} is missing and multiple files "
                        "contain its active cell. Restart the intended notebook's "
                        f"kernel, or set {NOTEBOOK_PATH_ENV}."
                    )
                match = candidate, snapshot
    if match is not None:
        return match
    raise NotebookNotFoundError(
        f"The original notebook path is missing: {original}. "
        f"Save and restart the notebook's kernel, or set {NOTEBOOK_PATH_ENV}."
    )


def _check_for_conflicting_identity(
    selected: Path, snapshot: NotebookNode, cell_id: str | None,
) -> None:
    # A new or legacy frontend cell can be absent from an otherwise valid file.
    # That matters for identity only if a different saved notebook owns the ID.
    if cell_id is None or _has_cell_id(snapshot, cell_id):
        return
    for sibling in _nearby_notebooks(selected.parent):
        if sibling == selected or sibling.is_symlink():
            continue
        try:
            _, other = read_saved_notebook(sibling)
        except NotebookReadError:
            continue
        if _has_cell_id(other, cell_id):
            raise NotebookAmbiguousError(
                f"The kernel points to {selected}, but the active cell is saved in "
                f"{sibling}. Open the intended notebook with a dedicated kernel, "
                f"or set {NOTEBOOK_PATH_ENV}."
            )


def _has_cell_id(snapshot: NotebookNode, cell_id: str) -> bool:
    return any(cell.cell_type == "code" and cell.get("id") == cell_id for cell in snapshot.cells)


def _nearby_notebooks(base: Path) -> list[Path]:
    try:
        return sorted(
            candidate
            for candidate in base.iterdir()
            if candidate.suffix.lower() == ".ipynb" and candidate.is_file()
        )
    except OSError as exc:
        raise NotebookNotFoundError(f"Could not inspect notebook directory: {base}") from exc


def _validated_path(path: Path, base: Path) -> Path:
    candidate = path if path.is_absolute() else base / path
    try:
        validate_local_path(candidate)
        resolved = candidate.resolve(strict=True)
        validate_local_path(resolved)
    except (OSError, RuntimeError, UnsupportedFormatError) as exc:
        raise NotebookNotFoundError(
            f"Saved notebook does not exist or cannot be accessed: {candidate}"
        ) from exc
    if not resolved.is_file() or resolved.suffix.lower() != ".ipynb":
        raise NotebookNotFoundError(f"Expected an existing .ipynb file, got: {resolved}")
    return resolved
