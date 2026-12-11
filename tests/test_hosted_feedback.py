import sys
from pathlib import Path
from types import SimpleNamespace

import nbformat
import pytest
from pypdf import PdfReader

import satypdf
from satypdf import detection, hosted


@pytest.fixture
def kernel(monkeypatch):
    monkeypatch.setattr(detection, "get_ipython", lambda: SimpleNamespace(kernel=object()))
    monkeypatch.delenv("SATYPDF_NOTEBOOK_PATH", raising=False)


def saved(path, title):
    nbformat.write(nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(title)]), path)


def test_colab_upload_and_cleanup(kernel, tmp_path, monkeypatch):
    uploads = []

    def upload_file(name):
        path = Path(name)
        saved(path, "Selected copy")
        uploads.append(path)

    monkeypatch.setenv("COLAB_RELEASE_TAG", "test")
    monkeypatch.setattr(hosted, "COLAB_OUTPUT", tmp_path)
    monkeypatch.setitem(sys.modules, "google.colab", SimpleNamespace(
        files=SimpleNamespace(upload_file=upload_file),
    ))
    result = satypdf.export()
    assert result == tmp_path / "notebook.pdf"
    assert "Selected copy" in PdfReader(result).pages[0].extract_text()
    assert not uploads[0].parent.exists()


def test_kaggle_requires_selection_and_writes_to_working(kernel, tmp_path, monkeypatch):
    inputs, working = tmp_path / "input", tmp_path / "working"
    inputs.mkdir()
    working.mkdir()
    saved(inputs / "one.ipynb", "First notebook")
    saved(inputs / "two.ipynb", "Second notebook")
    monkeypatch.setenv("KAGGLE_KERNEL_RUN_TYPE", "Interactive")
    monkeypatch.setattr(hosted, "KAGGLE_OUTPUT", working)
    monkeypatch.setattr(hosted, "KAGGLE_INPUT", inputs)
    monkeypatch.setattr("builtins.input", lambda _: "0")
    with pytest.raises(satypdf.NotebookNotFoundError):
        satypdf.export()
    assert not list(working.iterdir())
    monkeypatch.setattr("builtins.input", lambda _: "2")
    result = satypdf.export()
    assert result == working / "two.pdf"
    assert "Second notebook" in PdfReader(result).pages[0].extract_text()


def test_jupyter_result_is_one_passive_link(kernel, tmp_path, monkeypatch, capsys):
    source = tmp_path / "Saved # notes.ipynb"
    saved(source, "A saved notebook")
    monkeypatch.setenv("JPY_SESSION_NAME", str(source))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("warnings.warn", lambda *a, **kw: pytest.fail(str(a)))
        result = satypdf.export()
    assert isinstance(result, Path) and not capsys.readouterr().out
    bundle = result._repr_mimebundle_()
    assert str(result.resolve()) in bundle["text/plain"]
    assert bundle["text/html"].count("<a ") == 1
    assert 'href="./Saved%20%23%20notes.pdf"' in bundle["text/html"]
