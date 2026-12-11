import json
from pathlib import Path
from typing import Any

import nbformat
import pytest

from satypdf.errors import NotebookReadError
from satypdf.extraction import EXPORT_CELL_TAG, extract_notebook, is_export_only


def write_notebook(path: Path, cells: list[dict[str, Any]]) -> None:
    path.write_text(
        json.dumps(
            {
                "cells": cells,
                "metadata": {},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )


def test_extraction_preserves_order_saved_outputs_and_export_tag(
    tmp_path: Path,
) -> None:
    notebook_path = tmp_path / "analysis.ipynb"
    stream_output = {"output_type": "stream", "name": "stdout", "text": "saved\n"}
    rich_output = {
        "output_type": "display_data",
        "data": {
            "text/plain": "table",
            "image/png": "cG5n",
            "application/json": {"rows": [1, 2]},
        },
        "metadata": {},
    }
    write_notebook(
        notebook_path,
        [
            {
                "cell_type": "markdown",
                "id": "title",
                "metadata": {},
                "source": "# Title",
            },
            {
                "cell_type": "code",
                "execution_count": 1,
                "id": "saved-code",
                "metadata": {},
                "outputs": [stream_output, rich_output],
                "source": "print('saved')",
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "id": "export-cell",
                "metadata": {"tags": [EXPORT_CELL_TAG]},
                "outputs": [],
                "source": "satypdf.export()",
            },
        ],
    )

    extracted = extract_notebook(notebook_path)

    assert [cell.cell_type for cell in extracted.cells] == ["markdown", "code"]
    assert extracted.cells[1].source == "print('saved')"
    assert extracted.cells[1].outputs == (stream_output, rich_output)


def test_extraction_retains_empty_and_error_outputs(tmp_path: Path) -> None:
    notebook_path = tmp_path / "analysis.ipynb"
    error_output = {
        "output_type": "error",
        "ename": "ValueError",
        "evalue": "saved error",
        "traceback": ["ValueError: saved error"],
    }
    write_notebook(
        notebook_path,
        [
            {
                "cell_type": "code",
                "execution_count": 1,
                "id": "no-output",
                "metadata": {},
                "outputs": [],
                "source": "value = 1",
            },
            {
                "cell_type": "code",
                "execution_count": 2,
                "id": "error",
                "metadata": {},
                "outputs": [error_output],
                "source": "raise ValueError('saved error')",
            },
        ],
    )

    extracted = extract_notebook(notebook_path)

    assert extracted.cells[0].outputs == ()
    assert extracted.cells[1].outputs == (error_output,)


def test_only_standalone_export_cells_are_automatically_omitted(tmp_path: Path) -> None:
    path = tmp_path / "survey_v2-final.ipynb"
    cells = [
        nbformat.v4.new_code_cell(
            'import satypdf\nsatypdf.export("docs")',
            outputs=[nbformat.v4.new_output("stream", name="stdout", text="old export")],
        ),
        nbformat.v4.new_code_cell("value = 12\nsatypdf.export()"),
        nbformat.v4.new_markdown_cell("```python\n# This is code, not a title\n```"),
    ]
    nbformat.write(nbformat.v4.new_notebook(cells=cells), path)

    notebook = extract_notebook(path)

    assert notebook.title == "survey_v2-final"
    assert [cell.source for cell in notebook.cells] == [cell.source for cell in cells[1:]]


@pytest.mark.parametrize("content", ['{"cells":[1],"cells":[],"metadata":{},"nbformat":4,"nbformat_minor":5}', "[]", "null", "{}"])
def test_invalid_notebook_structure_reports_a_read_error(tmp_path: Path, content: str) -> None:
    path = tmp_path / "invalid.ipynb"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(NotebookReadError, match="valid saved notebook"):
        extract_notebook(path)

@pytest.mark.parametrize(
    "source",
    [
        "import satypdf\noutput = satypdf.export()\nprint(output)",
        "output = satypdf.export('report.docs')\nprint(str(output))",
        "print(satypdf.export('pdf'))",
        "result = satypdf.export()\nresult",
    ],
)
def test_output_path_reporting_is_export_only(source):
    assert is_export_only(source)
    assert not is_export_only(source + "\nprint('published figures')")
