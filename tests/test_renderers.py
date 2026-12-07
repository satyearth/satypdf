import base64
import io
import zipfile
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree

import nbformat
import pytest
from docx import Document
from PIL import Image, ImageDraw
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import LongTable, Paragraph

from satypdf.errors import UnsupportedOutputError
from satypdf.extraction import extract_notebook
from satypdf.render.docx import render_docx
from satypdf.render.pdf import (
    FRAME_HEIGHT,
    BotanicalDocument,
    KeepHeadingWithStart,
    _styles,
    _table,
    render_pdf,
)


def _chart_data() -> str:
    image = Image.new("RGB", (240, 120), "#F7F3E8")
    draw = ImageDraw.Draw(image)
    draw.line((12, 100, 65, 74, 128, 83, 190, 30, 230, 15), fill="#B65E43", width=4)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def _make_notebook(path: Path) -> Path:
    image = _chart_data()
    notebook = nbformat.v4.new_notebook(
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
        cells=[
            nbformat.v4.new_markdown_cell(
                "# Botanical notebook\n\n"
                "A **saved** result with $x^2$.\n\n"
                "| Bed | Yield |\n|---|---:|\n| Herb | 12 |"
            ),
            nbformat.v4.new_code_cell(
                "print('kept output')",
                execution_count=3,
                outputs=[
                    nbformat.v4.new_output(
                        "stream", name="stdout", text="kept output\n"
                    ),
                    nbformat.v4.new_output(
                        "display_data",
                        data={"image/png": image},
                        metadata={},
                    ),
                ],
            ),
            nbformat.v4.new_code_cell(
                "raise ValueError('saved error')",
                execution_count=4,
                outputs=[
                    nbformat.v4.new_output(
                        "error",
                        ename="ValueError",
                        evalue="saved error",
                        traceback=["ValueError: saved error"],
                    )
                ],
            ),
            nbformat.v4.new_markdown_cell(
                "![Chart](attachment:yield.png)",
                attachments={"yield.png": {"image/png": image}},
            ),
        ],
    )
    nbformat.write(notebook, path)
    return path


def test_pdf_and_docx_render_saved_content_and_all_output_kinds(
    tmp_path: Path,
) -> None:
    notebook = extract_notebook(_make_notebook(tmp_path / "field-notes.ipynb"))

    pdf_path = render_pdf(notebook, tmp_path / "nested" / "field-notes.pdf")
    docx_path = render_docx(notebook, tmp_path / "nested" / "field-notes.docx")

    assert pdf_path.read_bytes().startswith(b"%PDF-")
    assert pdf_path.stat().st_size > 10_000
    with zipfile.ZipFile(docx_path) as package:
        document_xml = package.read("word/document.xml")
        document_text = document_xml.decode("utf-8")
        footer_xml = package.read("word/footer1.xml").decode("utf-8")
        assert "kept output" in document_text
        assert "saved error" in document_text
        assert document_text.count("Botanical notebook") == 1
        assert "In [3]" in document_text
        assert "Out [3]" in document_text
        assert 'descr="Chart"' in document_text
        assert 'w:ascii="Botanical Mono"' in document_text
        assert "SatyPDF" not in document_text
        assert "Saved Notebook" not in document_text
        assert "Botanical Edition" not in document_text
        assert "field-notes" not in document_text
        assert 'w:instr="PAGE"' in footer_xml
        assert "SatyPDF" not in footer_xml
        root = ElementTree.fromstring(document_xml)
        namespaces = {
            "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        }
        tables = root.findall(".//w:tbl", namespaces)
        assert len(tables) >= 3
        markdown_header = tables[0].find(".//w:tr", namespaces)
        header_fill = markdown_header.find(".//w:shd", namespaces)
        assert header_fill.attrib[
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill"
        ] == "193E32"
        numeric_cell = tables[0].findall(".//w:tr", namespaces)[1].findall(
            "./w:tc", namespaces
        )[1]
        assert numeric_cell.find(".//w:jc", namespaces).attrib[
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
        ] == "right"
        assert "w:shd" in document_text
        assert any(name.startswith("word/media/") for name in package.namelist())
    reopened = Document(docx_path)
    assert len(reopened.tables) >= 3


def test_docx_inline_math_preserves_formula_size(tmp_path: Path) -> None:
    notebook_path = tmp_path / "math.ipynb"
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_markdown_cell(
                    r"Mean yield: $\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i$."
                )
            ]
        ),
        notebook_path,
    )

    docx_path = render_docx(extract_notebook(notebook_path), tmp_path / "math.docx")
    with zipfile.ZipFile(docx_path) as package:
        root = ElementTree.fromstring(package.read("word/document.xml"))
    namespaces = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    }
    image_height = int(
        root.find(".//wp:inline/wp:extent", namespaces).attrib["cy"]
    )

    assert image_height / 12_700 >= 20


def test_docx_display_math_line_spacing_contains_formula(tmp_path: Path) -> None:
    notebook_path = tmp_path / "display-math.ipynb"
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_markdown_cell(
                    "$$\n\\frac{1}{n}\\sum_{i=1}^{n} x_i\n$$"
                )
            ]
        ),
        notebook_path,
    )

    docx_path = render_docx(
        extract_notebook(notebook_path),
        tmp_path / "display-math.docx",
    )
    with zipfile.ZipFile(docx_path) as package:
        root = ElementTree.fromstring(package.read("word/document.xml"))
    namespaces = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    }
    image_paragraph = next(
        paragraph
        for paragraph in root.findall(".//w:p", namespaces)
        if paragraph.find(".//wp:inline/wp:extent", namespaces) is not None
    )
    image_height = int(
        image_paragraph.find(".//wp:inline/wp:extent", namespaces).attrib["cy"]
    )
    line_height = int(
        image_paragraph.find("./w:pPr/w:spacing", namespaces).attrib[
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}line"
        ]
    )

    assert line_height * 635 >= image_height
    assert image_paragraph.find("./w:pPr/w:spacing", namespaces).attrib[
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}lineRule"
    ] == "atLeast"


def test_docx_saved_image_line_spacing_contains_chart(tmp_path: Path) -> None:
    notebook_path = tmp_path / "chart.ipynb"
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_code_cell(
                    "display(chart)",
                    execution_count=1,
                    outputs=[
                        nbformat.v4.new_output(
                            "display_data",
                            data={"image/png": _chart_data()},
                            metadata={},
                        )
                    ],
                )
            ]
        ),
        notebook_path,
    )

    docx_path = render_docx(extract_notebook(notebook_path), tmp_path / "chart.docx")
    with zipfile.ZipFile(docx_path) as package:
        root = ElementTree.fromstring(package.read("word/document.xml"))
    namespaces = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    }
    image_paragraph = next(
        paragraph
        for paragraph in root.findall(".//w:p", namespaces)
        if paragraph.find(".//wp:inline/wp:extent", namespaces) is not None
    )
    image_height = int(
        image_paragraph.find(".//wp:inline/wp:extent", namespaces).attrib["cy"]
    )
    line_height = int(
        image_paragraph.find("./w:pPr/w:spacing", namespaces).attrib[
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}line"
        ]
    )

    assert line_height * 635 >= image_height
    assert image_paragraph.find("./w:pPr/w:spacing", namespaces).attrib[
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}lineRule"
    ] == "atLeast"


def test_docx_embeds_editable_monospace_face_and_preserves_traceback(tmp_path: Path) -> None:
    source = "\tvalue = 1  "
    error = nbformat.v4.new_output(
        "error", ename="ValueError", evalue="saved",
        traceback=["\x1b[31m  traceback value\x1b[0m", "ValueError: saved"],
    )
    path = tmp_path / "editable.ipynb"
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[nbformat.v4.new_code_cell(source, execution_count=0, outputs=[error])]
        ),
        path,
    )
    result = render_docx(extract_notebook(path), tmp_path / "editable.docx")
    reopened = Document(result)
    assert reopened.tables[0].cell(0, 1).text == source
    assert reopened.tables[1].cell(0, 0).text == "  traceback value\nValueError: saved"
    assert any(p.text == "In [0]" for p in reopened.paragraphs)
    with zipfile.ZipFile(result) as package:
        root = ElementTree.fromstring(package.read("word/fontTable.xml"))
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        face = root.find(f"./{word}font[@{word}name='Botanical Mono']/{word}embedRegular")
        key = UUID(face.attrib[f"{word}fontKey"]).bytes[::-1] * 2
        data = package.read("word/fonts/Mono-Regular.odttf")
        assert bytes(value ^ mask for value, mask in zip(data, key, strict=False))[:4] == (
            b"\x00\x01\x00\x00"
        )


def test_pdf_wraps_long_code_on_the_page_where_its_label_appears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "long.ipynb"
    source = "value = '" + "a" * 260 + "end'\n" + "\n".join(
        f"print({i})" for i in range(70)
    )
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_markdown_cell("# Saved notebook\n\n" + "Field notes. " * 40),
                nbformat.v4.new_code_cell(source, execution_count=3),
            ]
        ),
        path,
    )
    page_elements = []

    def record(document: BotanicalDocument, flowable: object) -> None:
        if isinstance(flowable, Paragraph) and flowable.getPlainText() == "In\xa0[3]":
            page_elements.append(("label", document.page))
        if isinstance(flowable, LongTable):
            page_elements.append(("lines", document.page))

    monkeypatch.setattr(BotanicalDocument, "afterFlowable", record)
    render_pdf(extract_notebook(path), tmp_path / "long.pdf")
    assert page_elements[:2] == [("label", 1), ("lines", 1)]
    assert page_elements[-1][1] > 1


def test_pdf_tables_repeat_headers_and_align_numeric_cells() -> None:
    table = _table(
        [["Site", "Value"], ["Herb", "12.5"], ["Grove", "missing"]] * 8,
        _styles(),
    )
    first, remainder = table.split(475, 130)
    assert remainder._cellvalues[0][0][0].getPlainText() == "Site"
    assert first._cellvalues[1][1][0].style.alignment == TA_RIGHT
    assert first._cellvalues[2][1][0].style.alignment == TA_LEFT


def test_export_fails_explicitly_for_unsupported_saved_output(tmp_path: Path) -> None:
    notebook_path = tmp_path / "unsupported.ipynb"
    notebook = nbformat.v4.new_notebook(
        cells=[
            nbformat.v4.new_code_cell(
                "display(widget)",
                execution_count=1,
                outputs=[
                    nbformat.v4.new_output(
                        "display_data",
                        data={"application/vnd.example.widget+json": {"state": 1}},
                        metadata={},
                    )
                ],
            )
        ]
    )
    nbformat.write(notebook, notebook_path)
    extracted = extract_notebook(notebook_path)

    with pytest.raises(UnsupportedOutputError, match="vnd.example.widget"):
        render_pdf(extracted, tmp_path / "unsupported.pdf")


def test_tables_align_numeric_headers_and_use_fixed_proportional_widths(
    tmp_path: Path,
) -> None:
    rows = [
        ["Bed", "Area (m²)", "Note"],
        ["Herb border", "3.2", "Centered summary note"],
        ["Kitchen plot", "5.0", "Secondary summary note"],
    ]
    pdf_table = _table(
        rows,
        _styles(),
        alignments=("left", "right", "center"),
    )
    assert pdf_table._cellvalues[0][1].style.alignment == TA_RIGHT
    assert pdf_table._cellvalues[0][2].style.alignment == TA_CENTER
    assert pdf_table._colWidths[2] > pdf_table._colWidths[1]

    notebook_path = tmp_path / "tables-and-lists.ipynb"
    nbformat.write(
        nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_markdown_cell(
                    "- Outer\n  - Inner\n\n"
                    "> Optical border quote\n\n"
                    "| Bed | Area (m²) | Note |\n"
                    "|:---|---:|:---:|\n"
                    "| Herb border | 3.2 | Centered summary note |"
                ),
                nbformat.v4.new_code_cell(
                    "fail()",
                    execution_count=1,
                    outputs=[
                        nbformat.v4.new_output(
                            "error",
                            ename="RuntimeError",
                            evalue="boom",
                            traceback=[f"  frame {i}" for i in range(12)],
                        )
                    ],
                ),
            ]
        ),
        notebook_path,
    )
    docx_path = render_docx(extract_notebook(notebook_path), tmp_path / "tables-and-lists.docx")
    with zipfile.ZipFile(docx_path) as package:
        root = ElementTree.fromstring(package.read("word/document.xml"))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    tables = root.findall(f".//{w}tbl")
    md_table = tables[0]
    assert md_table.find(f"./{w}tblPr/{w}tblLayout").attrib[f"{w}type"] == "fixed"
    grid_widths = [int(col.attrib[f"{w}w"]) for col in md_table.findall(f"./{w}tblGrid/{w}gridCol")]
    assert grid_widths[2] > grid_widths[1]
    header_cells = md_table.findall(f"./{w}tr")[0].findall(f"./{w}tc")
    assert header_cells[1].find(f".//{w}jc").attrib[f"{w}val"] == "right"
    assert header_cells[2].find(f".//{w}jc").attrib[f"{w}val"] == "center"
    # Long error panel splits across paragraphs inside the single output cell without cantSplit.
    error_table = tables[-1]
    assert error_table.find(f"./{w}tr/{w}trPr/{w}cantSplit") is None
    assert len(error_table.findall(f"./{w}tr/{w}tc/{w}p")) == 12


def test_keep_heading_with_start_splits_medium_tables_on_partial_pages(tmp_path: Path) -> None:
    styles = _styles()
    heading = Paragraph("Medium Table", styles["heading2"])
    rows = [["Site", "Value"]] + [[f"Site {i}", str(i)] for i in range(18)]
    table = _table(rows, styles)
    group = KeepHeadingWithStart([heading, table])
    canvas = Canvas(str(tmp_path / "dummy.pdf"))
    group.wrapOn(canvas, 480, FRAME_HEIGHT)
    assert group._H < FRAME_HEIGHT
    parts = group.splitOn(canvas, 480, 180)
    assert len(parts) == 2
