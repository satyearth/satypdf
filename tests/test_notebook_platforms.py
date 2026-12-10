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
    ("history", "cell_id", "running_source"),
    [
        (["print('data saved')"] * 2, "export-cell", EXPORT),
        (["print('new code')"], "export-cell", EXPORT),
        ([], "new-frontend-id", EXPORT),
        ([], None, EXPORT),
        ([], "export-cell", EXPORT.replace("export()", 'export("docs")')),
    ],
)
def test_reliable_kernel_path_exports_saved_state(tmp_path, monkeypatch, history, cell_id,
                                                  running_source):
    source = tmp_path / "linked.ipynb"
    saved(source)
    original = source.read_bytes()
    install_kernel(monkeypatch, cell_id=cell_id, source=running_source, history=history)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JPY_SESSION_NAME", str(source))
    with pytest.warns(RuntimeWarning, match="save the active notebook with its outputs"):
        assert satypdf.export() == source.with_suffix(".pdf")
    assert source.read_bytes() == original


def test_shared_kernel_conflicting_saved_cell_is_ambiguous(tmp_path, monkeypatch):
    source = tmp_path / "linked.ipynb"
    saved(source)
    saved(tmp_path / "other.ipynb", cell_id="other-export")
    install_kernel(monkeypatch, cell_id="other-export")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JPY_SESSION_NAME", str(source))
    with pytest.raises(satypdf.NotebookAmbiguousError, match="active cell is saved in"):
        satypdf.export()
    assert not list(tmp_path.glob("*.pdf"))


def test_invalid_launch_notebook_does_not_fall_back_to_neighbor(tmp_path, monkeypatch):
    linked = tmp_path / "linked.ipynb"
    linked.write_text("{}", encoding="utf-8")
    saved(tmp_path / "other.ipynb")
    install_kernel(monkeypatch)
    with pytest.raises(satypdf.NotebookReadError, match="linked.ipynb"):
        detection.discover_notebook(cwd=tmp_path, environ={"JPY_SESSION_NAME": str(linked)})


def test_missing_launch_path_never_selects_an_unrelated_file(tmp_path, monkeypatch):
    saved(tmp_path / "unrelated.ipynb", cell_id="unrelated")
    install_kernel(monkeypatch)
    with pytest.raises(satypdf.NotebookNotFoundError, match="original notebook path is missing"):
        detection.discover_notebook(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(tmp_path / "missing.ipynb")},
        )


def test_missing_request_metadata_does_not_hide_the_saved_session_path(tmp_path, monkeypatch):
    source = tmp_path / "notebook.ipynb"
    saved(source)
    shell = install_kernel(monkeypatch)
    shell.kernel.request["metadata"] = None
    with pytest.warns(RuntimeWarning, match="Using the saved notebook"):
        assert detection.detect_notebook_path(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(source)},
        ) == source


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
    with pytest.warns(RuntimeWarning, match="matching saved cell after a rename"):
        assert detection.detect_notebook_path(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(original)}
        ) == renamed
    saved(tmp_path / "duplicate.ipynb")
    with pytest.raises(satypdf.NotebookAmbiguousError, match="multiple files"):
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


@pytest.mark.parametrize("frontend", ["jupyter", "vscode"])
def test_saved_edit_keeps_the_recorded_output(tmp_path, monkeypatch, frontend):
    path = tmp_path / "notebook.ipynb"
    prior = "print('saved output')"
    saved(path, code=prior + "  # edited after running")
    if frontend == "vscode":
        uri = path.as_uri().replace("file:", "vscode-notebook-cell:")
        previous_id, current_id = uri + "#W1sZmlsZQ", uri + "#W2sZmlsZQ"
        environment = {}
    else:
        previous_id, current_id = "saved-data", "export-cell"
        environment = {"JPY_SESSION_NAME": str(path)}
    shell = install_kernel(
        monkeypatch, cell_id=current_id, source="\r\n\t\r\n" + EXPORT + " \t\r\n",
        history=[prior],
    )
    shell.last_execution_result = SimpleNamespace(
        execution_count=1, info=SimpleNamespace(raw_cell=prior, cell_id=previous_id),
    )
    with pytest.warns(RuntimeWarning):
        result = detection.discover_notebook(cwd=tmp_path, environ=environment)
    assert result.snapshot.cells[0].source.endswith("# edited after running")


def test_uses_one_snapshot_even_if_disk_changes_during_export(tmp_path, monkeypatch):
    path = tmp_path / "notebook.ipynb"
    saved(path, count=None)
    install_kernel(monkeypatch, history=["print('data saved')"])
    read_saved_notebook = detection.read_saved_notebook

    def finish_save(path):
        result = read_saved_notebook(path)
        saved(path, count=1)
        return result

    monkeypatch.setattr(detection, "read_saved_notebook", finish_save)
    with pytest.warns(RuntimeWarning):
        result = detection.discover_notebook(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(path)},
        )
    assert result.snapshot.cells[0].execution_count is None
    assert nbformat.read(path, as_version=4).cells[0].execution_count == 1


def test_retries_an_unreadable_snapshot_when_the_editor_finishes_writing(
    tmp_path, monkeypatch,
):
    path = tmp_path / "notebook.ipynb"
    path.write_bytes(b"")
    install_kernel(monkeypatch)
    monkeypatch.setattr(detection.time, "sleep", lambda _: saved(path))
    with pytest.warns(RuntimeWarning, match="Using the saved notebook"):
        result = detection.discover_notebook(
            cwd=tmp_path, environ={"JPY_SESSION_NAME": str(path)},
        )
    assert result.snapshot.cells[0].execution_count == 1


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
