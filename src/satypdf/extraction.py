"""Validated, non-executing extraction of saved notebook contents."""

import ast
import os
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import nbformat

from satypdf.design.markdown import parse_markdown, title_text
from satypdf.errors import NotebookReadError

EXPORT_CELL_TAG = "satypdf-export"
MAX_NOTEBOOK_BYTES = 256 * 1024 * 1024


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


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in saved notebook.")
        result[key] = value
    return result


def read_saved_notebook(notebook_path: Path) -> tuple[Path, nbformat.NotebookNode]:
    try:
        resolved_path = notebook_path.resolve(strict=True)
        with resolved_path.open("rb") as source:
            before = os.fstat(source.fileno())
            size = before.st_size
            if size > MAX_NOTEBOOK_BYTES:
                raise NotebookReadError(f"Saved notebook exceeds 256 MiB: {notebook_path}.")
            payload = source.read(min(size + 1, MAX_NOTEBOOK_BYTES))
            after = os.fstat(source.fileno())
            if len(payload) != size or after.st_size != size or after.st_mtime_ns != before.st_mtime_ns:
                raise NotebookReadError(f"Saved notebook changed while reading: {notebook_path}.")
        notebook = nbformat.reads(payload.decode("utf-8-sig"), as_version=4, object_pairs_hook=_unique_keys)
        nbformat.validate(notebook)
    except (
        AttributeError,
        OSError,
        RecursionError,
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
                title_text(str(block.content), block.references)
                for cell in cells
                if cell.cell_type == "markdown"
                for block in parse_markdown(cell.source)
                if block.kind == "heading" and block.level == 1 and block.indent == 0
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
    first = statements[0]
    if (
        isinstance(first, ast.Import) and len(first.names) == 1
        and first.names[0].name == "satypdf" and first.names[0].asname is None
    ):
        statements = statements[1:]
    names: set[str] = set()
    exported = False
    for statement in statements:
        if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name):
            if len(statement.targets) != 1 or not _export_call(statement.value):
                return False
            names.add(statement.targets[0].id)
            exported = True
        elif isinstance(statement, ast.Expr):
            value = statement.value
            if _export_call(value):
                exported = True
            elif isinstance(value, ast.Name) and value.id in names:
                continue
            elif _simple_call(value, "print"):
                argument = value.args[0]
                if _simple_call(argument, "str"):
                    argument = argument.args[0]
                if _export_call(argument):
                    exported = True
                elif not isinstance(argument, ast.Name) or argument.id not in names:
                    return False
            else:
                return False
        else:
            return False
    return exported


def _simple_call(node: ast.AST, name: str) -> bool:
    return (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        and node.func.id == name and len(node.args) == 1 and not node.keywords
    )


def _export_call(call: ast.AST) -> bool:
    if not isinstance(call, ast.Call):
        return False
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

