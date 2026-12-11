"""Run the saved export contract inside Jupyter Notebook 7 and JupyterLab.

Run directly in a test environment containing notebook, jupyterlab, ipykernel,
Playwright, and the SatyPDF dev extras. It uses an isolated loopback server and
browser profile. The optional SatyArt notebook is an existing saved fixture.
"""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

import nbformat
from docx import Document
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

V4 = nbformat.v4
VARIANTS = (
    (None, "Café study.pdf"),
    ("pdf", "Café study.pdf"),
    ("docs", "Café study.docx"),
    ("analysis.pdf", "analysis.pdf"),
    ("analysis.docs", "analysis.docx"),
    ("analysis.docx", "analysis.docx"),
)
OPENER = build_opener(ProxyHandler({}))


def fixture(path, variant, *, chart=None, live_probe=False):
    argument = "" if variant is None else repr(variant)
    export = V4.new_code_cell(f"import satypdf\nsatypdf.export({argument})", id="export-only")
    data = [
        V4.new_output("stream", name="stdout", text="Saved stream marker\n"),
        V4.new_output(
            "display_data", data={
                "text/html": "<table><thead><tr>"
                + "".join(f"<th>Field{i:02}</th>" for i in range(12))
                + "</tr></thead><tbody><tr>"
                + "".join(f"<td>Value{i:02}</td>" for i in range(12))
                + "</tr></tbody></table>",
            },
        ),
        V4.new_output("stream", name="stderr", text="Saved warning marker\n"),
        V4.new_output(
            "error", ename="ValueError", evalue="Saved traceback marker",
            traceback=["First traceback frame", "ValueError: Saved traceback marker"],
        ),
    ]
    if chart is not None:
        source = nbformat.read(chart, as_version=4)
        data.extend(
            output for cell in source.cells for output in cell.get("outputs", ())
            if any(mime.startswith("image/") for mime in output.get("data", {}))
        )
    cells = [
        V4.new_markdown_cell(
            "# Platform fixture\n\nA Unicode label café and equation $x^2$.",
            id="headline",
        ),
        V4.new_code_cell(
            'raise RuntimeError("Fixture must never rerun")\n' +
            "\n".join(f"# Preserved code line {i:02}" for i in range(30)),
            id="stored-data", execution_count=1, outputs=data,
        ),
    ]
    if live_probe:
        cells.append(V4.new_code_cell("print('live probe')", id="unsaved-output"))
    cells.append(export)
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(V4.new_notebook(cells=cells, metadata={
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}
    }), path)


def verify_output(path, *, charts):
    if path.suffix == ".pdf":
        doc = PdfReader(path)
        text = "\n".join(page.extract_text() for page in doc.pages).replace("\xa0", " ")
        if charts:
            # The Markdown equation and the two SatyArt snapshots.
            assert sum(len(page.images) for page in doc.pages) >= 3
    else:
        doc = Document(path)
        text = "\n".join(
            node.text for node in doc.element.body.xpath(".//w:t") if node.text
        )
        assert doc.tables
        if charts:
            assert len(doc.inline_shapes) >= 2
    markers = (
        "Platform fixture", "Fixture must never rerun", "Preserved code line 29",
        "Saved stream marker", "Value11", "Saved warning marker", "Saved traceback marker",
    )
    positions = [text.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert "satypdf.export" not in text


def request(base, token, url, method="GET"):
    req = Request(base + url, headers={"Authorization": "token " + token}, method=method)
    with OPENER.open(req, timeout=5) as response:
        payload = response.read()
        return json.loads(payload) if payload else None


@contextmanager
def server(root, workspace):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    token = secrets.token_urlsafe(24)
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, PYTHONUTF8="1")
    env.pop("SATYPDF_NOTEBOOK_PATH", None)
    for key in ("JUPYTER_CONFIG_DIR", "JUPYTER_RUNTIME_DIR", "JUPYTER_DATA_DIR",
                "IPYTHONDIR", "MPLCONFIGDIR"):
        location = workspace / key.lower()
        location.mkdir()
        env[key] = str(location)
    commands = [
        sys.executable, "-m", "jupyterlab", f"--ServerApp.root_dir={root}",
        "--ServerApp.ip=127.0.0.1", f"--ServerApp.port={port}",
        "--ServerApp.port_retries=0", "--ServerApp.open_browser=False",
        "--ServerApp.terminals_enabled=False", f"--IdentityProvider.token={token}",
    ]
    log_path = workspace / "server.log"
    with log_path.open("wb") as log, subprocess.Popen(
        commands, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
    ) as process:
        try:
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline and process.poll() is None:
                try:
                    request(base, token, "/api/status")
                except OSError:
                    time.sleep(0.25)
                else:
                    break
            else:
                raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace")
                                   .replace(token, "<test token>")[-4000:])
            yield base, token
        finally:
            if process.poll() is None:
                try:
                    request(base, token, "/api/shutdown", "POST")
                    process.wait(timeout=15)
                except (OSError, subprocess.TimeoutExpired):
                    process.terminate()
                    process.wait(timeout=15)


def editor_page(browser_context, base, token, frontend, root, path):
    page = browser_context.new_page()
    relative = path.relative_to(root).as_posix()
    url = frontend + quote(relative)
    response = page.goto(base + url + "?token=" + token, wait_until="domcontentloaded")
    assert response is not None and response.ok, f"{frontend} failed to open the fixture"
    page.locator(".jp-Notebook .jp-CodeCell").last.wait_for(timeout=25_000)
    for _ in range(80):
        sessions = request(base, token, "/api/sessions")
        for session in sessions:
            kernel = session["kernel"]
            if (
                session["path"] == relative
                and kernel["connections"] > 0
                and kernel["execution_state"] == "idle"
            ):
                return page
        page.wait_for_timeout(250)
    raise AssertionError(f"The kernel for {path.name} did not connect.")


def run_cell(page, ordinal=-1):
    cell = page.locator(".jp-Notebook .jp-CodeCell").nth(ordinal)
    cell.scroll_into_view_if_needed()
    cell.locator(".jp-InputArea").click()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+Enter")
    return cell


def wait_for_file(page, path):
    for _ in range(120):
        if path.is_file():
            return
        if page.locator(".jp-OutputArea-output").get_by_text("NotebookUnsavedError").count():
            break
        page.wait_for_timeout(250)
    output = page.locator(".jp-OutputArea-output").all_inner_texts()
    raise AssertionError(f"Missing {path.name}. Browser output: {output[-3:]}")


def verify_notebooks(base, token, root, chart, browser_context):
    for frontend in ("/lab/tree/", "/notebooks/"):
        keep = None
        for index, (argument, filename) in enumerate(VARIANTS):
            folder = root / frontend.split("/")[1] / f"Run {index + 1}"
            notebook = folder / "Café study.ipynb"
            fixture(notebook, argument, chart=chart)
            # A second notebook is present in the very same directory.
            nbformat.write(V4.new_notebook(cells=[V4.new_markdown_cell("Unrelated")]),
                           folder / "Unrelated.ipynb")
            page = editor_page(browser_context, base, token, frontend, root, notebook)
            run_cell(page)
            target = folder / filename
            wait_for_file(page, target)
            link = page.locator(".jp-Notebook .jp-CodeCell").last.get_by_role("link", name=filename)
            link.wait_for()
            assert link.count() == 1
            response = page.request.get(link.evaluate("(a) => a.href"))
            assert response.ok and response.body() == target.read_bytes()
            verify_output(target, charts=chart is not None)
            assert not list(folder.glob(".satypdf-*"))
            if index == 0:
                keep = page
            else:
                sessions = request(base, token, "/api/sessions")
                assert len({session["kernel"]["id"] for session in sessions}) >= 2
                relative = notebook.relative_to(root).as_posix()
                current = next(session for session in sessions if session["path"] == relative)
                page.close()
                request(base, token, "/api/sessions/" + current["id"], "DELETE")
        keep.close()
        print(f"{frontend} passed all six exports with concurrent notebooks and kernels.", flush=True)

    notebook = root / "Unsaved" / "Café study.ipynb"
    fixture(notebook, None, live_probe=True)
    page = editor_page(browser_context, base, token, "/lab/tree/", root, notebook)
    live = run_cell(page, -2)
    live.locator(".jp-OutputArea-output").get_by_text("live probe", exact=True).wait_for()
    assert not nbformat.read(notebook, as_version=4).cells[-2].outputs
    export_cell = run_cell(page)
    export_cell.locator(".jp-OutputArea-output").get_by_text(
        "Exported", exact=True,
    ).first.wait_for()
    target = notebook.with_suffix(".pdf")
    wait_for_file(page, target)
    assert sum(p.extract_text().count("live probe") for p in PdfReader(target).pages) == 1
    target.unlink()
    page.keyboard.press("Control+s")
    for _ in range(60):
        if nbformat.read(notebook, as_version=4).cells[-2].outputs:
            break
        page.wait_for_timeout(100)
    run_cell(page)
    wait_for_file(page, notebook.with_suffix(".pdf"))
    assert sum(p.extract_text().count("live probe") for p in PdfReader(target).pages) == 2
    page.close()
    print("JupyterLab exported only the saved outputs before and after a frontend save.", flush=True)


def verify_rename(base, token, root, browser_context):
    folder = root / "Rename"
    original = folder / "Before rename.ipynb"
    fixture(original, None)
    page = editor_page(browser_context, base, token, "/lab/tree/", root, original)
    renamed = original.with_name("Café renamed.ipynb")
    original.rename(renamed)
    run_cell(page)
    target = renamed.with_suffix(".pdf")
    wait_for_file(page, target)
    verify_output(target, charts=False)
    assert not original.with_suffix(".pdf").exists()
    page.close()
    print("JupyterLab recovered a same-directory rename with the existing kernel.", flush=True)


def verify_saved_edit(base, token, root, browser_context, *, expect_failure=False):
    for frontend in ("/lab/tree/", "/notebooks/"):
        notebook = root / frontend.split("/")[1] / "SavedEdit" / "Café study.ipynb"
        fixture(notebook, None, live_probe=True)
        page = editor_page(browser_context, base, token, frontend, root, notebook)
        live = run_cell(page, -2)
        live.locator(".jp-OutputArea-output").get_by_text("live probe", exact=True).wait_for()
        live.locator(".cm-content").click()
        page.keyboard.press("End")
        page.keyboard.insert_text("  # edited after execution")
        page.keyboard.press("Control+s")
        for _ in range(100):
            cell = nbformat.read(notebook, as_version=4).cells[-2]
            if "edited after execution" in cell.source and cell.outputs:
                break
            page.wait_for_timeout(100)
        else:
            raise AssertionError("The edited cell and its last output were not saved.")
        export = run_cell(page)
        if expect_failure:
            export.get_by_text("NotebookUnsavedError").first.wait_for(timeout=10_000)
        else:
            target = notebook.with_suffix(".pdf")
            wait_for_file(page, target)
            text = " ".join(p.extract_text() for p in PdfReader(target).pages)
            assert "edited after execution" in text and "live probe" in text
        page.close()
        print(f"{frontend} saved edit: {'reproduced rejection' if expect_failure else 'passed'}",
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, default=None)
    parser.add_argument("--satyart-notebook", type=Path)
    parser.add_argument("--browser", default="chromium")
    parser.add_argument("--rename-only", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="satypdf-frontend-", dir=args.scratch) as directory:
        workspace = Path(directory).resolve()
        root = workspace / "fixture"
        root.mkdir()
        with server(root, workspace) as (base, token), sync_playwright() as play:
            browser = play.chromium.launch(
                channel=None if args.browser == "chromium" else args.browser,
                args=["--disable-background-networking"],
                timeout=30_000,
            )
            context = browser.new_context()
            server_host = urlsplit(base).netloc
            context.route(
                "**/*",
                lambda route: route.continue_()
                if urlsplit(route.request.url).netloc == server_host else route.abort(),
            )
            print(f"Notebook {version('notebook')}, JupyterLab {version('jupyterlab')}, "
                  f"IPykernel {version('ipykernel')}, browser {browser.version}", flush=True)
            if not args.rename_only:
                verify_notebooks(base, token, root, args.satyart_notebook, context)
                verify_saved_edit(base, token, root, context)
            verify_rename(base, token, root, context)
            browser.close()


if __name__ == "__main__":
    main()
