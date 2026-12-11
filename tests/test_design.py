import base64
from io import BytesIO

import pytest
from PIL import Image

from satypdf.design.markdown import parse_markdown
from satypdf.design.markup import inline_spans
from satypdf.design.math import render_math_png
from satypdf.design.outputs import classify_output
from satypdf.design.presentation import (
    prepare_output,
    resolve_output,
    table_column_alignments,
    table_column_widths,
)
from satypdf.design.syntax import code_lines
from satypdf.errors import UnsupportedMathError, UnsupportedOutputError


def test_inline_currency_identifiers_and_math_remain_distinct():
    spans = inline_spans(r"**Cost is $100 and *$200***. my_variable_name, \$5, $x_i^2$.")
    assert "".join(span.text for span in spans) == (
        "Cost is $100 and $200. my_variable_name, $5, x_i^2."
    )
    assert [span.text for span in spans if span.kind == "notebook_inline_math"] == ["x_i^2"]
    assert any(span.text == "$200" and span.bold and span.italic for span in spans)


def test_numbers_followed_by_variables_remain_inline_math():
    spans = inline_spans("Cost $100 and $200. Formulas $2 x$ and $2 x + 1$.")
    assert [span.text for span in spans if span.kind == "notebook_inline_math"] == [
        "2 x", "2 x + 1",
    ]
    assert "$100 and $200" in spans[0].text


def test_list_heading_keeps_its_number_depth_and_text():
    blocks = parse_markdown("3. #### Nested **heading**\n4. Next")
    assert [(b.kind, b.content, b.level) for b in blocks] == [
        ("heading", "3. Nested **heading**", 4),
        ("list", ["Next"], 4),
    ]
    assert blocks[0].indent == 1


def test_terminal_formatting_preserves_each_saved_progress_update():
    output = {
        "output_type": "stream",
        "name": "stderr",
        "text": "\x1b[?25l\r0%\x1b[2K\r50%\x1b[1A\b100%\x1b[?25h",
    }
    assert prepare_output(output).content == "\n0%\n50%\n100%"


def test_fallback_uses_saved_image_alternative_and_reports_the_choice():
    payload = BytesIO()
    Image.new("RGB", (8, 8), "white").save(payload, format="JPEG")
    output = {
        "output_type": "display_data",
        "data": {
            "image/png": "bad!",
            "image/jpeg": base64.b64encode(payload.getvalue()).decode("ascii"),
            "text/plain": "Figure repr",
        },
    }
    with pytest.warns(RuntimeWarning, match="image/png.*image/jpeg"):
        assert prepare_output(output).content == payload.getvalue()
    del output["data"]["image/jpeg"]
    with pytest.raises(UnsupportedOutputError, match="image/png"):
        prepare_output(output)


def test_botanical_markdown_parser_keeps_supported_block_order() -> None:
    blocks = parse_markdown(
        "# Heading\n\nA *note* with $x^2$.\n\n"
        "| Bed | Yield |\n|---|---:|\n| Herb | 12 |\n\n"
        "```python\nprint('saved')\n```\n\n"
        "$$\n\\sum_i x_i\n$$\n\n> A field note.\n\n- First\n- Second"
    )

    assert [block.kind for block in blocks] == [
        "heading",
        "paragraph",
        "table",
        "code",
        "math",
        "quote",
        "list",
    ]
    assert blocks[2].content == [["Bed", "Yield"], ["Herb", "12"]]
    assert blocks[3].language == "python"
    assert blocks[4].content == r"\sum_i x_i"
    assert blocks[5].content == "A field note."
    assert blocks[6].content == ["First", "Second"]


def test_syntax_highlighting_preserves_lines_and_code_content() -> None:
    lines = code_lines("count = 2\nprint(count)\n", "python")

    assert len(lines) == 2
    assert "".join(span.text for span in lines[0]) == "count = 2"
    assert "".join(span.text for span in lines[1]) == "print(count)"
    assert {span.color for span in lines[0]} != {"#242923"}


def test_highlighting_preserves_tabs_indentation_and_trailing_spaces() -> None:
    source = "\tvalue = 1  \n\n  # saved comment"
    lines = code_lines(source)
    assert ["".join(span.text for span in line) for line in lines] == source.splitlines()


def test_saved_html_tables_and_markdown_output_have_renderable_fallbacks() -> None:
    output = {
        "output_type": "display_data",
        "data": {
            "text/html": "<table><tr><th>Bed</th></tr><tr><td>Herb &amp; mint</td></tr></table>",
            "text/plain": "fallback",
        },
        "metadata": {},
    }

    resolved = resolve_output(classify_output(output), output)

    assert resolved.kind == "table"
    assert resolved.content.rows == [["Bed"], ["Herb & mint"]]
    assert resolved.content.header_rows == 1
    assert parse_markdown("| A | B |\n|---|---|\n| x | y |")[0].content == [
        ["A", "B"],
        ["x", "y"],
    ]


def test_saved_html_keeps_spanned_table_values_and_authored_notes() -> None:
    output = {
        "output_type": "display_data",
        "data": {
            "text/html": (
                "<table><caption>Yield log</caption><thead>"
                "<tr><th rowspan='2'>Bed</th><th colspan='2'>Yield</th></tr>"
                "<tr><th>Spring</th><th>Fall</th></tr></thead>"
                "<tr><td>Herb</td><td>12</td><td>8</td></tr></table>"
                "<p>Original note</p>"
            )
        },
    }
    table = resolve_output(classify_output(output), output).content
    assert table.rows == [
        ["Bed", "Yield", ""], ["", "Spring", "Fall"], ["Herb", "12", "8"]
    ]
    assert table.header_rows == 2
    assert (table.before, table.after) == ("Yield log", "Original note")


def test_saved_html_rejects_oversized_expanded_grid() -> None:
    output = {
        "output_type": "display_data",
        "data": {"text/html": "<table><tr><td rowspan='500' colspan='1000'>A</td></tr>"
                 + "<tr></tr>" * 499 + "</table>"},
    }

    with pytest.raises(UnsupportedOutputError, match="grid size"):
        resolve_output(classify_output(output), output)


def test_saved_raster_uses_only_the_declared_image_decoder() -> None:
    payload = BytesIO()
    Image.new("RGB", (8, 8)).save(payload, format="BMP")
    output = {
        "output_type": "display_data",
        "data": {"image/png": base64.b64encode(payload.getvalue()).decode("ascii")},
    }

    with pytest.raises(UnsupportedOutputError, match="Cannot decode saved image/png"):
        resolve_output(classify_output(output), output)


def test_unrenderable_outputs_are_reported_with_their_mime_type() -> None:
    output = {
        "output_type": "display_data",
        "data": {"application/vnd.example.private+json": {"rows": [1]}},
        "metadata": {},
    }

    with pytest.raises(UnsupportedOutputError, match="application/vnd.example.private"):
        resolve_output(classify_output(output), output)


def test_math_is_typeset_locally_and_unsupported_latex_is_explicit() -> None:
    image = render_math_png(r"\frac{a}{b} + \alpha")

    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(BytesIO(image)) as formula:
        assert formula.convert("RGB").getpixel((0, 0)) == (252, 250, 245)
    with pytest.raises(UnsupportedMathError, match="Cannot typeset"):
        render_math_png(r"\notacommand{x}")


def test_markdown_parses_nested_lists_and_table_column_alignments() -> None:
    blocks = parse_markdown(
        "- Top item\n"
        "  - Nested bullet\n"
        "    1. Deep ordered\n\n"
        "| Bed | Area | Notes |\n"
        "|:---|---:|:---:|\n"
        "| Herb | 3.2 | Moist |"
    )

    assert [block.kind for block in blocks] == ["list", "list", "list", "table"]
    assert [(block.indent, block.level) for block in blocks[:3]] == [(0, 0), (1, 0), (2, 1)]
    assert blocks[3].alignments == ("left", "right", "center")


def test_table_layout_helpers_weight_widths_and_align_numeric_headers() -> None:
    rows = [
        ["ID", "Description", "Score"],
        ["1", "Detailed longitudinal calibration notes across sites", "98.4"],
        ["2", "Second observation with extended narrative description", "91.2"],
    ]
    widths = table_column_widths(rows, 480.0)
    assert len(widths) == 3
    assert abs(sum(widths) - 480.0) < 1e-6
    assert widths[1] > widths[2] > widths[0]
    assert table_column_alignments(rows) == ("right", "left", "right")
