from pathlib import Path

import pytest

from satypdf.detection import NOTEBOOK_PATH_ENV, detect_notebook_path
from satypdf.errors import NotebookAmbiguousError, NotebookNotFoundError


def test_discovers_only_notebook_in_working_directory(tmp_path: Path) -> None:
    notebook = tmp_path / "analysis.ipynb"
    notebook.touch()

    assert detect_notebook_path(cwd=tmp_path) == notebook.resolve()


def test_explicit_and_environment_paths_are_supported(tmp_path: Path) -> None:
    notebook = tmp_path / "nested" / "analysis.ipynb"
    notebook.parent.mkdir()
    notebook.touch()

    assert (
        detect_notebook_path("nested/analysis.ipynb", cwd=tmp_path)
        == notebook.resolve()
    )
    assert (
        detect_notebook_path(
            cwd=tmp_path,
            environ={NOTEBOOK_PATH_ENV: str(notebook)},
        )
        == notebook.resolve()
    )


def test_ambiguous_directory_fails_instead_of_guessing(tmp_path: Path) -> None:
    (tmp_path / "first.ipynb").touch()
    (tmp_path / "second.ipynb").touch()

    with pytest.raises(NotebookAmbiguousError, match="More than one notebook"):
        detect_notebook_path(cwd=tmp_path)


def test_missing_or_invalid_notebook_fails_explicitly(tmp_path: Path) -> None:
    with pytest.raises(NotebookNotFoundError, match="No saved"):
        detect_notebook_path(cwd=tmp_path)
    (tmp_path / "notes.txt").touch()
    with pytest.raises(NotebookNotFoundError, match="Expected an existing"):
        detect_notebook_path("notes.txt", cwd=tmp_path)

