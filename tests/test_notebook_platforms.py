import json
from types import SimpleNamespace

import nbformat
import pytest

import satypdf
from satypdf import detection

V4 = nbformat.v4
EXPORT = "import satypdf\nsatypdf.export()"


class Kernel:
    def __init__(self, source, cell_id):
        self.request = {
            "header": {"msg_type": "execute_request"},
            "metadata": {"cellId": cell_id},
            "content": {"code": source, "store_history": True},
        }

    def get_parent(self, channel):
        assert channel == "shell"
        return self.request


def install_kernel(monkeypatch, *, cell_id="export-cell", source=EXPORT, history=(), **namespace):
    inputs = ["", *history, source]
    shell = SimpleNamespace(
        kernel=Kernel(source, cell_id),
        user_ns=namespace,
        execution_count=len(inputs) - 1,
        history_manager=SimpleNamespace(input_hist_raw=inputs),
    )
    monkeypatch.setattr(detection, "get_ipython", lambda: shell)
    return shell


def saved(path, *, cell_id="export-cell", code="print('data saved')", count=1):
    snapshot = V4.new_notebook(cells=[
        V4.new_code_cell(code, id="saved-data", execution_count=count),
        V4.new_code_cell(EXPORT, id=cell_id),
    ])
    path.write_text(json.dumps(snapshot), encoding="utf-8")


def test_verified_kernel_cell_keeps_existing_snapshot(tmp_path, monkeypatch):
    source = tmp_path / "Café notebook.ipynb"
    saved(source)
    saved(tmp_path / "other.ipynb", cell_id="unrelated-cell")
    install_kernel(monkeypatch, history=["print('data saved')"])
    with pytest.warns(RuntimeWarning, match="Unsaved editor changes"):
        result = detection.discover_notebook(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(source)}
        )
    assert result.path == source
    assert len(result.snapshot.cells) == 2


@pytest.mark.parametrize(
    ("data", "count", "history", "cell_id", "message"),
    [
        ("print('data saved')", 1, ["print('data saved')"] * 2, "export-cell", "execution 2"),
        ("print('data saved')", 1, ["print('new code')"], "export-cell", "execution 1"),
        ("print('data saved')", 1, [], "different-notebook", "export cell does not match"),
    ],
)
def test_stale_or_shared_kernel_evidence_stops_export(
    tmp_path, monkeypatch, data, count, history, cell_id, message,
):
    source = tmp_path / "linked.ipynb"
    saved(source, code=data, count=count)
    install_kernel(monkeypatch, cell_id=cell_id, history=history)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JPY_SESSION_NAME", str(source))
    with pytest.raises(satypdf.NotebookUnsavedError, match=message):
        satypdf.export()
    assert list(tmp_path.iterdir()) == [source]


def test_rename_recovers_only_a_single_matching_local_file(tmp_path, monkeypatch):
    original = tmp_path / "original.ipynb"
    renamed = tmp_path / "Renamed café.ipynb"
    saved(renamed)
    install_kernel(monkeypatch)
    with pytest.warns(RuntimeWarning, match="matching saved cell after a rename"):
        assert detection.detect_notebook_path(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(original)}
        ) == renamed
    saved(tmp_path / "another.ipynb", cell_id="some-other-cell")
    with pytest.raises(satypdf.NotebookNotFoundError, match="possibly because it was renamed"):
        detection.detect_notebook_path(cwd=tmp_path, environ={"JPY_SESSION_NAME": str(original)})


def test_vscode_current_local_uri_takes_priority_after_rename(tmp_path, monkeypatch):
    source = tmp_path / "Renamed café #2.ipynb"
    saved(source)
    cell_uri = source.as_uri().replace("file:", "vscode-notebook-cell:") + "#W1sZmlsZQ"
    install_kernel(
        monkeypatch, cell_id=cell_uri,
        __vsc_ipynb_file__=str(tmp_path / "old.ipynb"),
    )
    with pytest.warns(RuntimeWarning):
        assert detection.detect_notebook_path(cwd=tmp_path, environ={}) == source


def test_vscode_rejects_nonfile_notebook_uri(tmp_path, monkeypatch):
    install_kernel(monkeypatch, cell_id="vscode-notebook-cell:/fake.ipynb#W0sdW50aXRsZWQ")
    with pytest.raises(satypdf.NotebookNotFoundError, match="local saved notebook URI"):
        detection.detect_notebook_path(cwd=tmp_path, environ={})


@pytest.mark.parametrize(
    ("marker", "platform"),
    [("COLAB_RELEASE_TAG", "Google Colab"), ("KAGGLE_KERNEL_RUN_TYPE", "Kaggle")],
)
def test_hosted_kernels_use_explicit_saved_copy(tmp_path, monkeypatch, marker, platform):
    source = tmp_path / "downloaded.ipynb"
    saved(source)
    install_kernel(monkeypatch)
    with pytest.raises(satypdf.NotebookNotFoundError, match=platform):
        detection.detect_notebook_path(cwd=tmp_path, environ={marker: "present"})
    with pytest.warns(RuntimeWarning, match="explicitly selected"):
        assert detection.detect_notebook_path(
            cwd=tmp_path, environ={marker: "present", "SATYPDF_NOTEBOOK_PATH": str(source)}
        ) == source
