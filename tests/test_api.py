import json
from pathlib import Path

import pytest

from satypdf import export


def test_export_writes_pdf_without_executing_notebook(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notebook = tmp_path / "analysis.ipynb"
    notebook.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": None,
                        "id": "dangerous-to-execute",
                        "metadata": {},
                        "outputs": [],
                        "source": "raise RuntimeError('must not run')",
                    }
                ],
                "metadata": {},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )
    original = notebook.read_bytes()
    monkeypatch.chdir(tmp_path)

    output = export()

    assert output == tmp_path / "analysis.pdf"
    assert output.is_file()
    assert notebook.read_bytes() == original


@pytest.mark.parametrize(
    ("argument", "filename"),
    [
        ("pdf", "analysis.pdf"),
        ("docs", "analysis.docx"),
        ("analysis.pdf", "analysis.pdf"),
        ("analysis.docs", "analysis.docx"),
        ("analysis.docx", "analysis.docx"),
    ],
)
def test_export_argument_selects_the_document_format_and_filename(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    argument: str,
    filename: str,
) -> None:
    notebook = tmp_path / "analysis.ipynb"
    notebook.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "markdown",
                        "id": "content",
                        "metadata": {},
                        "source": "# Saved content",
                    }
                ],
                "metadata": {},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    output = export(argument)

    assert output.name == filename
    assert output.is_file()
    if output.suffix == ".pdf":
        assert output.read_bytes().startswith(b"%PDF-")
    else:
        assert output.read_bytes().startswith(b"PK")


def test_export_accepts_only_one_positional_argument() -> None:
    with pytest.raises(TypeError):
        export(destination="pdf")
    with pytest.raises(TypeError):
        export("pdf", "docs")
