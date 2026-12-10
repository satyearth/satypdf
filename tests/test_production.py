import base64
import io
import socket
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import nbformat
import pytest
from docx import Document
from PIL import Image
from pypdf import PdfReader

import satypdf
from satypdf import api, detection
from satypdf.design.html import parse_saved_html
from satypdf.design.svg import render_svg_png
from satypdf.errors import (
    ExportDestinationError,
    NotebookNotFoundError,
    UnsupportedOutputError,
)

V4 = nbformat.v4


def _saved(path: Path, *cells: object) -> bytes:
    nbformat.write(V4.new_notebook(cells=list(cells)), path)
    return path.read_bytes()


def _pdf_text(path: Path) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(path).pages)


def test_pdf_keeps_emoji_and_markdown_text_searchable(tmp_path, monkeypatch):
    source = tmp_path / "report.ipynb"
    _saved(source, V4.new_markdown_cell("Budget $100 and $200. my_variable_name 😀. $x_i^2$"))
    monkeypatch.chdir(tmp_path)
    document = satypdf.export()
    assert "Budget $100 and $200. my_variable_name 😀." in _pdf_text(document)


def test_windows_font_fallback_keeps_cjk_searchable(tmp_path, monkeypatch):
    from satypdf.render.pdf_text import _local_fallbacks

    if not all(
        any(path.is_file() for path in _local_fallbacks(ord(char))) for char in ("中", "か", "한")
    ):
        pytest.skip("CJK fallback system faces are unavailable")
    text = "中文 日本語 かな 한글"
    _saved(tmp_path / "report.ipynb", V4.new_markdown_cell(text))
    monkeypatch.chdir(tmp_path)
    assert text in _pdf_text(satypdf.export())


def test_unsupported_pdf_script_leaves_docx_text_and_source_intact(tmp_path, monkeypatch):
    source = tmp_path / "report.ipynb"
    text = "हिन्दी में सहेजा गया पाठ।"
    original = _saved(source, V4.new_markdown_cell(text))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(UnsupportedOutputError, match="Use DOCX"):
        satypdf.export()
    assert not source.with_suffix(".pdf").exists()
    assert text in [p.text for p in Document(satypdf.export("docs")).paragraphs]
    assert source.read_bytes() == original


def _png_data() -> bytes:
    target = io.BytesIO()
    Image.new("RGB", (80, 40), "#193E32").save(target, format="PNG")
    return target.getvalue()


def test_nested_attachments_reference_links_and_zero_numbering_in_documents(
    tmp_path, monkeypatch,
):
    source = tmp_path / "notebook.ipynb"
    encoded = base64.b64encode(_png_data()).decode("ascii")
    original = _saved(source, V4.new_markdown_cell(
        "# [Field notes][guide]\n\n"
        "0. Start [the guide][guide]\n"
        "   - Before ![List chart](attachment:one.png) after.\n"
        "   - > See ![Quoted chart](attachment:two.png) below.\n"
        "1. Next. Math $2 x$ and $2 x + 1$. Budget $100 and $200.\n\n"
        "| Link |\n| --- |\n| [Guide][guide] |\n\n"
        "[guide]: https://example.org/g",
        attachments={
            "one.png": {"image/png": encoded},
            "two.png": {"image/png": encoded},
        },
    ))
    monkeypatch.chdir(tmp_path)

    pdf = satypdf.export()
    pdf_text = _pdf_text(pdf)
    assert "0. Start" in " ".join(pdf_text.split())
    assert "1. Next." in " ".join(pdf_text.split())
    assert pdf_text.count("https://example.org/g") == 3
    assert "$100 and $200" in pdf_text
    contents = b"".join(page.get_contents().get_data() for page in PdfReader(pdf).pages)
    assert contents.count(b" Do") == 4
    assert b"List chart" in contents and b"Quoted chart" in contents

    docx = Document(satypdf.export("docs"))
    text = "\n".join(paragraph.text for paragraph in docx.paragraphs)
    assert "0.  Start" in text and "1.  Next." in text
    assert text.count("https://example.org/g") == 2
    assert "https://example.org/g" in docx.tables[0].cell(1, 0).text
    assert "$100 and $200" in text
    assert {shape._inline.docPr.get("descr") for shape in docx.inline_shapes} == {
        "List chart", "Quoted chart",
    }
    assert len(docx.element.xpath(".//m:oMath")) == 2
    assert source.read_bytes() == original


def test_existing_destination_and_publication_race_preserve_files(tmp_path, monkeypatch):
    source = tmp_path / "analysis.ipynb"
    original = _saved(source, V4.new_code_cell("raise RuntimeError('execution forbidden')"))
    target = tmp_path / "analysis.docx"
    target.write_bytes(b"existing")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ExportDestinationError, match="already exists"):
        satypdf.export("analysis.docs")
    assert target.read_bytes() == b"existing"
    assert source.read_bytes() == original

    def competing_write(notebook, staged):
        staged.write_bytes(b"rendered")
        (tmp_path / "race.pdf").write_bytes(b"other writer")
        return staged

    monkeypatch.setattr(api, "render_pdf", competing_write)
    with pytest.raises(ExportDestinationError, match="already exists"):
        satypdf.export("race.pdf")
    assert (tmp_path / "race.pdf").read_bytes() == b"other writer"
    assert not list(tmp_path.glob(".satypdf-*"))


@pytest.mark.parametrize("destination", ["\\\\example.invalid\\share\\report.pdf",
                                         "CON.pdf", "report:stream.pdf"])
def test_unsafe_destination_is_rejected_before_creating_files(tmp_path, monkeypatch, destination):
    _saved(tmp_path / "analysis.ipynb")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(satypdf.UnsupportedFormatError):
        satypdf.export(destination)
    assert sorted(item.name for item in tmp_path.iterdir()) == ["analysis.ipynb"]


def test_kernel_uses_its_saved_path_or_fails_without_guessing(tmp_path, monkeypatch):
    _saved(tmp_path / "unrelated.ipynb")
    editor = tmp_path / "editor"
    editor.mkdir()
    intended = editor / "correct.ipynb"
    _saved(intended)
    shell = SimpleNamespace(kernel=object(), user_ns={"__vsc_ipynb_file__": str(intended)})
    monkeypatch.setattr(detection, "get_ipython", lambda: shell)
    with pytest.warns(RuntimeWarning, match="kernel's path hint"):
        assert detection.detect_notebook_path(cwd=tmp_path, environ={}) == intended
    shell.user_ns.clear()
    with pytest.raises(NotebookNotFoundError, match="reliable local notebook path"):
        detection.detect_notebook_path(cwd=tmp_path, environ={"JPY_SESSION_NAME": "unrelated.ipynb"})


@pytest.mark.parametrize("destination", ["analysis.pdf", "analysis.docx"])
def test_interactive_only_output_fails_cleanly_with_location(tmp_path, monkeypatch, destination):
    source = tmp_path / "analysis.ipynb"
    original = _saved(
        source,
        V4.new_markdown_cell("# Saved analysis"),
        V4.new_code_cell(
            "raise RuntimeError('execution forbidden')",
            outputs=[
                V4.new_output("stream", name="stdout", text="saved"),
                V4.new_output(
                    "display_data",
                    data={"application/vnd.plotly.v1+json": {"data": []}, "text/plain": "Figure()"},
                ),
            ],
        ),
    )
    monkeypatch.chdir(tmp_path)
    with pytest.raises(UnsupportedOutputError, match="Cell 2, saved output 2.*plotly"):
        satypdf.export(destination)
    assert source.read_bytes() == original
    assert sorted(item.name for item in tmp_path.iterdir()) == ["analysis.ipynb"]


def test_safe_svg_preserves_geometry_and_disallows_external_resources():
    chart = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="80">'
        '<rect width="240" height="80" fill="#193e32"/></svg>'
    )
    with Image.open(io.BytesIO(render_svg_png(chart))) as raster:
        assert abs(raster.width / raster.height - 3) < 0.01
        assert raster.getpixel((0, 0))[:3] == (25, 62, 50)
    for content in (
        '<image href="file:///not-a-local-chart.png" width="10" height="10"/>',
        '<use href="https://example.invalid/vector.svg#p"/>',
        '<style>@import "https://example.invalid/color.css";</style>',
        '<script>window.alert(1)</script>',
    ):
        with pytest.raises(UnsupportedOutputError):
            render_svg_png(chart.replace("</svg>", content + "</svg>"))


def test_public_export_preserves_searchable_unicode_images_and_native_equations(
    tmp_path, monkeypatch,
):
    image = _png_data()
    encoded = base64.b64encode(image).decode()
    source = tmp_path / "calibration.ipynb"
    code = "if True:\n    score = 'café μ'  # preserved  spacing"
    original = _saved(
        source,
        V4.new_markdown_cell(
            "# Calibration study\n\nPrediction error $e_i = y_i - \\hat{y}_i$.\n\n"
            "$$\\frac{a}{b}+x^2$$\n\n"
            "Chart follows ![Calibration trace](attachment:plot.png) with a saved note.",
            attachments={"plot.png": {"image/png": encoded}},
        ),
        V4.new_code_cell(
            code, execution_count=1,
            outputs=[
                V4.new_output("stream", name="stdout", text="vector = [0.20, 0.42] ✓\n"),
                V4.new_output(
                    "display_data",
                    data={"image/png": encoded, "application/vnd.plotly.v1+json": {"data": []}},
                ),
                V4.new_output("stream", name="stderr", text="Warning: few samples\n"),
                V4.new_output(
                    "error", ename="ValueError", evalue="saved exception",
                    traceback=["Traceback (most recent call last):", "ValueError: saved exception"],
                ),
            ],
        ),
        V4.new_code_cell('import satypdf\nsatypdf.export("docs")'),
    )
    monkeypatch.chdir(tmp_path)

    def deny_network(*args, **kwargs):
        pytest.fail("export attempted network access")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    pdf = satypdf.export()
    docx = satypdf.export("docs")
    assert source.read_bytes() == original
    text = _pdf_text(pdf).replace("\xa0", " ")
    for value in ("Calibration study", "    score = 'café μ'  # preserved  spacing", " ✓",
                  "with a saved note.", "vector = [0.20, 0.42]", "Warning: few samples",
                  "ValueError: saved exception"):
        assert value in text
    assert text.index("vector =") < text.index("Warning:") < text.index("ValueError:")
    assert "satypdf.export" not in text
    assert "Generated by" not in text
    page = PdfReader(pdf).pages[0]
    static_chart = [output.image for output in page.images if output.image.size == (80, 40)]
    assert static_chart and static_chart[0].getpixel((0, 0))[:3] == (25, 62, 50)
    assert any("/FontFile2" in font.get_object().get("/FontDescriptor", {})
               for font in page["/Resources"]["/Font"].values())

    document = Document(docx)
    assert document.tables[0].cell(1, 1).text == code.splitlines()[1]
    assert document.tables[-1].cell(0, 0).text.endswith("ValueError: saved exception")
    with ZipFile(docx) as package:
        xml = package.read("word/document.xml")
        assert b"<m:f>" in xml and b"<m:sSup>" in xml
        assert b"Calibration trace" in xml
        assert b"Generated by" not in xml
        assert any(package.read(name) == image for name in package.namelist()
                   if name.startswith("word/media/"))


def test_large_wide_saved_table_and_notebook_keep_all_available_values(tmp_path, monkeypatch):
    rows = 60
    metrics = 17
    header = "<th>SampleID</th>" + "".join(f"<th>Metric{i:02}</th>" for i in range(metrics))
    values = [
        [f"Row{row:02}", *(f"V{row:02}{col:02}" for col in range(metrics))]
        for row in range(rows)
    ]
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in values)
    html = f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"
    cells = [V4.new_code_cell(f"label = 'cell_{i:03}'") for i in range(140)]
    cells.insert(75, V4.new_code_cell("display(frame)", outputs=[
        V4.new_output("display_data", data={"text/html": html}),
    ]))
    _saved(tmp_path / "study.ipynb", *cells)
    monkeypatch.chdir(tmp_path)

    document = Document(satypdf.export("docs"))
    table_values = {c.text for table in document.tables for row in table.rows for c in row.cells}
    text = _pdf_text(satypdf.export()).replace("\xa0", " ")
    assert text.count("SampleID") >= 3
    assert text.index("cell_074") < text.index("V0000") < text.index("cell_075")
    assert all(value in text and value in table_values for row in values for value in row)
    assert "cell_139" in text


def test_empty_notebook_creates_a_single_pdf_page_and_editable_title(tmp_path, monkeypatch):
    _saved(tmp_path / "empty-example.ipynb")
    monkeypatch.chdir(tmp_path)
    assert len(PdfReader(satypdf.export()).pages) == 1
    assert Document(satypdf.export("docs")).paragraphs[0].text == "empty-example"


def test_multiple_html_tables_keep_original_notes_and_table_order(tmp_path, monkeypatch):
    html = (
        "<p>Prior quarter</p><table><tr><th>Product</th><th>Count</th></tr>"
        "<tr><td>Before</td><td>3</td></tr></table><p>Current quarter</p>"
        "<table><tr><th>Product</th><th>Count</th></tr>"
        "<tr><td>After</td><td>5</td></tr></table>"
    )
    _saved(tmp_path / "analysis.ipynb", V4.new_code_cell("display(results)", outputs=[
        V4.new_output("display_data", data={"text/html": html}),
    ]))
    monkeypatch.chdir(tmp_path)
    pdf_text = _pdf_text(satypdf.export())
    expected = ("Prior quarter", "Before", "Current quarter", "After")
    assert sorted(expected, key=pdf_text.index) == list(expected)
    doc = Document(satypdf.export("docs"))
    assert [table.cell(1, 0).text for table in doc.tables[1:]] == ["Before", "After"]


def test_malformed_table_never_drops_an_existing_cell() -> None:
    with pytest.raises(UnsupportedOutputError, match="unclosed cell"):
        parse_saved_html("<table><tr><td>must be kept<td>another value</td></tr></table>")


def test_long_traceback_is_complete_and_failure_leaves_no_new_directory(tmp_path, monkeypatch):
    lines = [f"  Error frame {i:03}" for i in range(115)] + ["ValueError: saved"]
    traceback = V4.new_output("error", ename="ValueError", evalue="saved", traceback=lines)
    source = tmp_path / "analysis.ipynb"
    _saved(source, V4.new_code_cell("raise ValueError('never executed')", outputs=[traceback]))
    monkeypatch.chdir(tmp_path)
    pdf = PdfReader(satypdf.export())
    assert len(pdf.pages) >= 3
    text = "\n".join(page.extract_text() for page in pdf.pages).replace("\xa0", " ")
    offsets = [text.index(value.lstrip()) for value in lines]
    assert offsets == sorted(offsets)
    assert Document(satypdf.export("docs")).tables[-1].cell(0, 0).text == "\n".join(lines)

    _saved(source, V4.new_code_cell("display(widget)", outputs=[
        V4.new_output("display_data", data={"application/vnd.jupyter.widget-view+json": {}}),
    ]))
    with pytest.raises(UnsupportedOutputError, match="widget"):
        satypdf.export("new-dir/nested/failed.pdf")
    assert not (tmp_path / "new-dir").exists()
