"""Validated, non-executing extraction of saved notebook contents."""

import ast
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import nbformat

from satypdf.design.markdown import parse_markdown, title_text
from satypdf.errors import NotebookReadError

EXPORT_CELL_TAG = "satypdf-export"


@dataclass(frozen=True)
class NotebookCell:
    """A notebook cell and its saved outputs, retained in source order."""

    cell_type: str
    source: str
    execution_count: int | None
    outputs: tuple[dict[str, Any], ...]
    tags: tuple[str, ...]
    attachments: dict[str, dict[str, Any]]


@dataclass(frozen=True)
class ExtractedNotebook:
    """Saved notebook data needed by document renderers."""

    path: Path
    cells: tuple[NotebookCell, ...]
    language: str
    title: str | None = None


def extract_notebook(path: str | Path) -> ExtractedNotebook:
    """Read and validate a notebook without executing any of its cells."""
    notebook_path = Path(path).expanduser()
    resolved_path, notebook = read_saved_notebook(notebook_path)
    return extract_snapshot(resolved_path, notebook)


def read_saved_notebook(notebook_path: Path) -> tuple[Path, nbformat.NotebookNode]:
    try:
        resolved_path = notebook_path.resolve(strict=True)
        notebook = nbformat.read(resolved_path, as_version=4)
        nbformat.validate(notebook)
    except (
        AttributeError,
        OSError,
        TypeError,
        UnicodeError,
        ValueError,
        nbformat.validator.ValidationError,
    ) as exc:
        raise NotebookReadError(
            f"Could not read a valid saved notebook at {notebook_path}. "
            "Check the file and save it again in your notebook editor."
        ) from exc
    return resolved_path, notebook


def extract_snapshot(resolved_path: Path, notebook: nbformat.NotebookNode) -> ExtractedNotebook:
    """Extract the same snapshot that was checked by notebook discovery."""
    cells: list[NotebookCell] = []
    for cell in notebook.cells:
        tags = tuple(cell.get("metadata", {}).get("tags", ()))
        if EXPORT_CELL_TAG in tags or (
            cell.cell_type == "code"
            and is_export_only(cell.source)
        ):
            continue
        saved_outputs = tuple(
            deepcopy(dict(output)) for output in cell.get("outputs", ())
        )
        cells.append(
            NotebookCell(
                cell_type=cell.cell_type,
                source=cell.source,
                execution_count=cell.get("execution_count"),
                outputs=saved_outputs,
                tags=tags,
                attachments=deepcopy(dict(cell.get("attachments", {}))),
            )
        )

    metadata = notebook.metadata
    language = (
        metadata.get("language_info", {}).get("name")
        or metadata.get("kernelspec", {}).get("language")
        or "python"
    )
    title = metadata.get("title")
    if not isinstance(title, str) or not title.strip():
        title = next(
            (
                title_text(str(block.content))
                for cell in cells
                if cell.cell_type == "markdown"
                for block in parse_markdown(cell.source)
                if block.kind == "heading" and block.level == 1
            ),
            None,
        )
    if not title:
        title = resolved_path.stem
    return ExtractedNotebook(
        path=resolved_path,
        cells=tuple(cells),
        language=str(language),
        title=title.strip(),
    )


def is_export_only(source: str) -> bool:
    if "satypdf" not in source:
        return False
    try:
        statements = ast.parse(source).body
    except SyntaxError:
        return False
    if not statements:
        return False
    *setup, statement = statements
    if setup and not (
        len(setup) == 1
        and isinstance(setup[0], ast.Import)
        and len(setup[0].names) == 1
        and setup[0].names[0].name == "satypdf"
        and setup[0].names[0].asname is None
    ):
        return False
    if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
        return False
    call = statement.value
    function = call.func
    return (
        isinstance(function, ast.Attribute)
        and function.attr == "export"
        and isinstance(function.value, ast.Name)
        and function.value.id == "satypdf"
        and not call.keywords
        and len(call.args) <= 1
        and all(isinstance(arg, ast.Constant) and isinstance(arg.value, str) for arg in call.args)
    )

