"""Editable python-docx renderer for saved notebooks."""

from io import BytesIO
from math import ceil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, UnidentifiedImageError

from satypdf.design.markdown import MarkdownBlock, parse_markdown
from satypdf.design.markup import References, inline_spans
from satypdf.design.math import MATH_RENDER_DPI, render_math_png
from satypdf.design.outputs import OutputBlock
from satypdf.design.presentation import (
    attachment_image,
    content_location,
    document_markdown,
    is_numeric,
    prepare_output,
    renderable_text,
    table_alignment_bands,
    table_bands,
    table_column_alignments,
    table_column_widths,
)
from satypdf.design.syntax import code_lines, code_wrap_indent
from satypdf.design.tokens import BOTANICAL
from satypdf.design.word_fonts import embed_docx_fonts
from satypdf.design.word_math import native_equation
from satypdf.errors import UnsupportedOutputError
from satypdf.extraction import ExtractedNotebook, NotebookCell

PAGE_WIDTH_IN = BOTANICAL.page_width_in
CONTENT_WIDTH_IN = (
    PAGE_WIDTH_IN - BOTANICAL.margin_left_in - BOTANICAL.margin_right_in
)
CONTENT_HEIGHT_PT = (
    BOTANICAL.page_height_in - BOTANICAL.margin_top_in - BOTANICAL.margin_bottom_in
) * 72
CODE_COLUMNS = int((CONTENT_WIDTH_IN * 72 - 47) / (BOTANICAL.code_size_pt * 0.6))


def render_docx(notebook: ExtractedNotebook, destination: str | Path) -> Path:
    """Render saved notebook cells and outputs as an editable Botanical DOCX."""
    output_path = Path(destination).expanduser()
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(BOTANICAL.page_width_in)
    section.page_height = Inches(BOTANICAL.page_height_in)
    section.left_margin = Inches(BOTANICAL.margin_left_in)
    section.right_margin = Inches(BOTANICAL.margin_right_in)
    section.top_margin = Inches(BOTANICAL.margin_top_in)
    section.bottom_margin = Inches(BOTANICAL.margin_bottom_in)
    section.header_distance = Inches(BOTANICAL.header_in)
    section.footer_distance = Inches(BOTANICAL.footer_in)
    _set_page_background(document)
    _set_styles(document)
    _set_footer(section)
    embed_docx_fonts(document)

    title, promoted_title, markdown = document_markdown(notebook)
    if not promoted_title:
        document.add_paragraph(renderable_text(title), style="Title")

    for index, cell in enumerate(notebook.cells):
        body = document._element.body
        before_count = len(body)
        if cell.cell_type == "markdown":
            with content_location(index + 1):
                _render_markdown(document, cell, markdown[index])
            if len(body) > before_count and body[-2].tag == qn("w:p"):
                last_block = markdown[index][-1] if markdown[index] else None
                if last_block is not None and last_block.kind not in {"heading", "title"}:
                    last_p = document.paragraphs[-1]
                    current_after = last_p.paragraph_format.space_after
                    if current_after is None or current_after.pt < BOTANICAL.cell_spacing_pt:
                        last_p.paragraph_format.space_after = Pt(BOTANICAL.cell_spacing_pt)
            elif len(body) > before_count and body[-2].tag == qn("w:tbl"):
                _gap(document, 6)
        elif cell.cell_type == "raw":
            with content_location(index + 1):
                _add_code_table(document, cell.source, "text")
                _gap(document, 6)
        elif cell.cell_type == "code":
            _render_code_cell(document, cell, notebook.language, index + 1, is_first=(index == 0))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.core_properties.title = title
    document.core_properties.author = ""
    document.core_properties.subject = ""
    document.core_properties.keywords = ""
    document.core_properties.comments = ""
    document.core_properties.last_modified_by = ""
    document.save(output_path)
    return output_path


def _set_styles(document: Document) -> None:
    styles = document.styles
    normal = styles["Normal"]
    _set_font(normal, BOTANICAL.body_font, BOTANICAL.body_size_pt, BOTANICAL.ink)
    _minimum_leading(normal, BOTANICAL.paragraph_leading_pt)
    normal.paragraph_format.space_after = Pt(8)
    footer = styles["Footer"]
    _set_font(footer, BOTANICAL.body_font, 8, BOTANICAL.muted)
    _remove_style_borders(footer)

    title = ("Title", BOTANICAL.title_size_pt, BOTANICAL.title_leading_pt, 0, BOTANICAL.title_after_pt)
    headings = [
        (f"Heading {level}", *metrics)
        for level, metrics in enumerate((*BOTANICAL.headings, *([BOTANICAL.headings[-1]] * 3)), 1)
    ]
    for name, size, leading, before, after in [title, *headings]:
        style = styles[name]
        compact = name not in {"Title", "Heading 1", "Heading 2"}
        family = BOTANICAL.body_font if compact else BOTANICAL.heading_font
        _set_font(style, family, size, BOTANICAL.forest)
        style.font.bold = compact
        style.font.italic = False
        _minimum_leading(style, leading)
        _remove_style_borders(style)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.keep_together = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)


def _set_font(style: object, family: str, size: float, color: str) -> None:
    style.font.name = family
    style.font.size = Pt(size)
    style.font.color.rgb = _rgb(color)
    _set_run_fonts(style._element.get_or_add_rPr(), family)


def _remove_style_borders(style: object) -> None:
    properties = style._element.get_or_add_pPr()
    borders = properties.find(qn("w:pBdr"))
    if borders is not None:
        properties.remove(borders)


def _set_page_background(document: Document) -> None:
    background = OxmlElement("w:background")
    background.set(qn("w:color"), BOTANICAL.ivory.lstrip("#"))
    document._element.insert(0, background)
    settings = document.settings._element
    display_background = OxmlElement("w:displayBackgroundShape")
    display_background.set(qn("w:val"), "true")
    settings.append(display_background)


def _set_footer(section: object) -> None:
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.space_after = Pt(0)
    footer.paragraph_format.line_spacing = Pt(10)
    _append_page_field(footer)


def _append_page_field(paragraph: object) -> None:
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    for font_slot in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{font_slot}"), BOTANICAL.body_font)
    properties.append(fonts)
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), "16")
    properties.append(size)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), BOTANICAL.muted.lstrip("#"))
    properties.append(color)
    run.append(properties)
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def _set_paragraph_border(
    paragraph: object,
    edge: str,
    color: str,
    *,
    size: str,
    space: str,
) -> None:
    paragraph_properties = paragraph._p.get_or_add_pPr()
    borders = paragraph_properties.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        paragraph_properties.append(borders)
    border = OxmlElement(f"w:{edge}")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), size)
    border.set(qn("w:space"), space)
    border.set(qn("w:color"), color.lstrip("#"))
    borders.append(border)


def _render_markdown(
    document: Document,
    cell: NotebookCell,
    blocks: list[MarkdownBlock],
) -> None:
    for block in blocks:
        if block.kind == "attachment":
            _add_image(
                document, attachment_image(cell, str(block.content)),
                alt_text=block.alt_text, indent_pt=14 * block.indent,
            )
        else:
            _render_markdown_block(document, block)


def _render_markdown_block(document: Document, block: MarkdownBlock) -> None:
    if block.kind in {"heading", "title"}:
        style = "Title" if block.kind == "title" else f"Heading {min(block.level, 6)}"
        paragraph = document.add_paragraph(style=style)
        if block.indent:
            paragraph.paragraph_format.left_indent = Pt(14 * block.indent)
        _add_markdown_runs(paragraph, str(block.content), references=block.references)
    elif block.kind == "paragraph":
        paragraph = document.add_paragraph()
        if block.indent:
            paragraph.paragraph_format.left_indent = Pt(14 * block.indent)
        _add_markdown_runs(
            paragraph,
            str(block.content),
            references=block.references,
            math_width=CONTENT_WIDTH_IN * 72 - 14 * block.indent,
        )
    elif block.kind == "quote":
        paragraph = document.add_paragraph()
        indent_offset = 14 * block.indent
        paragraph.paragraph_format.left_indent = Pt(11 + indent_offset)
        paragraph.paragraph_format.space_before = Pt(4)
        paragraph.paragraph_format.space_after = Pt(10)
        _set_paragraph_border(
            paragraph, "left", BOTANICAL.terracotta, size="10", space="10"
        )
        _minimum_leading(paragraph, 16)
        _add_markdown_runs(
            paragraph,
            str(block.content),
            references=block.references,
            math_width=CONTENT_WIDTH_IN * 72 - 11 - indent_offset,
        )
        for run in paragraph.runs:
            if run.font.name is None:
                _style_run(run, color=BOTANICAL.forest, family=BOTANICAL.heading_font, size=11)
                run.italic = True
    elif block.kind == "list":
        base_indent = 14 * (block.indent + 1)
        bullet = "◦  " if block.indent % 2 else "•  "
        for index, item in enumerate(block.content):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.left_indent = Pt(base_indent)
            paragraph.paragraph_format.first_line_indent = Pt(-14)
            paragraph.paragraph_format.space_after = Pt(4)
            marker = f"{index + block.level}.  " if block.ordered else bullet
            _style_run(
                paragraph.add_run(marker), color=BOTANICAL.muted, family=BOTANICAL.body_font
            )
            _add_markdown_runs(
                paragraph,
                str(item),
                references=block.references,
                math_width=CONTENT_WIDTH_IN * 72 - base_indent,
            )
    elif block.kind == "table":
        bands = list(table_bands(block.content))
        align_bands = table_alignment_bands(block.alignments, len(block.content[0]))
        for band, align_band in zip(bands, align_bands, strict=True):
            _add_table(
                document, band, markdown=True, alignments=align_band,
                references=block.references,
            )
            _gap(document, 6)
    elif block.kind in {"code", "literal"}:
        _add_code_table(
            document,
            str(block.content),
            block.language or "text",
            indent_pt=14 * block.indent,
        )
        _gap(document, 6)
    elif block.kind == "math":
        _add_math(document, str(block.content))
    elif block.kind == "rule":
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(4)
        paragraph.paragraph_format.space_after = Pt(8)
        paragraph.paragraph_format.line_spacing = Pt(2)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        _set_paragraph_border(
            paragraph, "bottom", BOTANICAL.rule, size="4", space="3"
        )
    else:
        raise UnsupportedOutputError(f"Cannot render Markdown block {block.kind!r}.")


def _add_markdown_runs(
    paragraph: object, text: str, *, math_width: float = CONTENT_WIDTH_IN * 72,
    references: References | None = None,
) -> None:
    renderable_text(text)
    for span in inline_spans(text, references):
        if span.kind == "notebook_inline_math":
            _add_inline_math(paragraph, span.text, max_width=math_width)
            continue
        run = paragraph.add_run(span.text)
        if span.kind == "code_inline":
            _style_run(
                run,
                color=BOTANICAL.inline_code_color,
                family=BOTANICAL.code_font,
                size=BOTANICAL.inline_code_size_pt,
            )
        elif span.kind == "destination":
            _style_run(run, color=BOTANICAL.muted, family=BOTANICAL.body_font)
        else:
            if span.bold:
                run.bold = True
            if span.italic:
                run.italic = True
        if span.linked:
            run.underline = True


def _add_code_table(
    document: Document, source: str, language: str, *, indent_pt: float = 0.0
) -> None:
    lines = code_lines(renderable_text(source), language)
    table = document.add_table(rows=0, cols=2)
    table.style = "Normal Table"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    total_width_pt = CONTENT_WIDTH_IN * 72 - indent_pt
    gutter = max(28, 12 + len(str(len(lines))) * BOTANICAL.line_number_size_pt * 0.65)
    code_width = total_width_pt - gutter
    _set_fixed_table_layout(table, [gutter, code_width], indent_pt=indent_pt)
    table.columns[0].width = Pt(gutter)
    table.columns[1].width = Pt(code_width)
    row_pad = round(BOTANICAL.code_row_padding_pt * 20)
    edge_pad = round(BOTANICAL.code_padding_pt * 20)
    for number, spans in enumerate(lines, start=1):
        row = table.add_row()
        number_cell, code_cell = row.cells
        number_cell.width = Pt(gutter)
        code_cell.width = Pt(code_width)
        top = number == 1
        bottom = number == len(lines)
        for cell, left, right in ((number_cell, 120, 100), (code_cell, 140, 160)):
            _shade_cell(cell, BOTANICAL.code_background)
            _set_cell_margins(
                cell,
                top=edge_pad if top else row_pad,
                bottom=edge_pad if bottom else row_pad,
                start=left,
                end=right,
            )
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            edges = ["left" if cell is number_cell else "right"]
            if top:
                edges.append("top")
            if bottom:
                edges.append("bottom")
            _set_cell_borders(cell, {edge: BOTANICAL.rule for edge in edges})
        text = "".join(span.text for span in spans)
        expanded = text.expandtabs(4)
        columns = len(expanded)
        if columns <= CODE_COLUMNS * 4:
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        line_number = number_cell.paragraphs[0]
        line_number.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        line_number.paragraph_format.space_before = Pt(0.75)
        code = code_cell.paragraphs[0]
        for paragraph in (line_number, code):
            paragraph.paragraph_format.space_after = Pt(0)
            _minimum_leading(paragraph, BOTANICAL.code_leading_pt)
            paragraph.paragraph_format.widow_control = False
        line_run = line_number.add_run(str(number))
        _style_run(
            line_run, color=BOTANICAL.muted, family=BOTANICAL.code_font,
            size=BOTANICAL.line_number_size_pt,
        )
        if columns > CODE_COLUMNS:
            indent = code_wrap_indent(expanded)
            code.paragraph_format.left_indent = Pt(indent)
            code.paragraph_format.first_line_indent = Pt(-indent)
        if "\t" in text:
            for tab in range(4, CODE_COLUMNS, 4):
                code.paragraph_format.tab_stops.add_tab_stop(
                    Pt(tab * BOTANICAL.code_size_pt * 0.6)
                )
        for span in spans:
            run = code.add_run(span.text)
            _style_run(
                run, color=span.color, family=BOTANICAL.code_font, size=BOTANICAL.code_size_pt,
            )
            run.bold = span.bold
        if not spans:
            _style_run(code.add_run(), family=BOTANICAL.code_font, size=BOTANICAL.code_size_pt)


def _render_code_cell(
    document: Document,
    cell: NotebookCell,
    language: str,
    number: int,
    *,
    is_first: bool = False,
) -> None:
    body = document._element.body
    start = len(body) - 1
    execution = cell.execution_count if cell.execution_count is not None else " "
    _add_cell_label(
        document,
        f"In [{execution}]",
        before=0 if is_first else BOTANICAL.cell_spacing_pt,
    )
    with content_location(number):
        _add_code_table(document, cell.source, language)
    end_of_code = len(body) - 1
    code_height = _estimated_code_height(cell.source)

    show_label = True
    output_height = 0.0
    for index, output in enumerate(cell.outputs, 1):
        with content_location(number, index):
            block = prepare_output(output)
            is_display = output["output_type"] in {"display_data", "execute_result"}
            if show_label and is_display:
                _add_cell_label(document, f"Out [{execution}]", before=5)
                show_label = False
                output_height += BOTANICAL.label_leading_pt + 8
            else:
                _gap(document, 5)
                output_height += 5
            output_height += _render_output(document, block)

    if len(cell.source.splitlines()) <= 14 and code_height < CONTENT_HEIGHT_PT * 0.85:
        # Word evaluates keep-next for each paragraph in a table row. Apply it
        # to both columns and stop at the last row when the output is too tall.
        end = (
            len(body) - 1
            if cell.outputs and code_height + output_height <= CONTENT_HEIGHT_PT * 0.48
            else end_of_code
        )
        elements = body[start:end]
        paragraphs = [paragraph for element in elements for paragraph in element.iter(qn("w:p"))]
        final = elements[-1]
        final_row = final[-1] if final.tag == qn("w:tbl") else final
        stop = set(final_row.iter(qn("w:p")))
        for paragraph in paragraphs:
            if paragraph not in stop:
                paragraph.get_or_add_pPr().get_or_add_keepNext().val = True
    if body[-2].tag == qn("w:tbl"):
        _gap(document, 6)
    elif cell.outputs:
        last_p = document.paragraphs[-1]
        current_after = last_p.paragraph_format.space_after
        if current_after is None or current_after.pt < BOTANICAL.cell_spacing_pt:
            last_p.paragraph_format.space_after = Pt(BOTANICAL.cell_spacing_pt)


def _estimated_code_height(source: str) -> float:
    lines = source.splitlines() or [""]
    row_pitch = BOTANICAL.code_leading_pt + 2 * BOTANICAL.code_row_padding_pt
    wrapped = sum(max(1, ceil(len(line.expandtabs(4)) / CODE_COLUMNS)) for line in lines)
    return wrapped * row_pitch + 2 * BOTANICAL.code_padding_pt + 24


def _gap(document: Document, height: float) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = Pt(height)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    run = paragraph.add_run()
    run.font.size = Pt(1)


def _add_cell_label(document: Document, text: str, *, before: float = 0) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(2.5)
    paragraph.paragraph_format.line_spacing = Pt(BOTANICAL.label_leading_pt)
    paragraph.paragraph_format.keep_with_next = True
    _style_run(
        paragraph.add_run(text), color=BOTANICAL.muted, family=BOTANICAL.code_font,
        size=BOTANICAL.label_size_pt,
    )


def _render_output(document: Document, block: OutputBlock) -> float:
    if block.kind == "tables":
        height = 0.0
        for index, table in enumerate(block.content):
            if index:
                _gap(document, 6)
                height += 6
            height += _render_output(document, OutputBlock("table", table, block.label))
        return height
    if block.kind == "table":
        table = block.content
        if table.before:
            before = document.add_paragraph(renderable_text(table.before))
            before.paragraph_format.keep_with_next = True
        height = 0.0
        for index, band in enumerate(table_bands(table.rows)):
            if index:
                _gap(document, 6)
                height += 6
            height += _add_table(document, band, header_rows=table.header_rows)
        if table.after:
            document.add_paragraph(renderable_text(table.after))
        return height + sum(
            (note.count("\n") + 1) * BOTANICAL.paragraph_leading_pt
            for note in (table.before, table.after)
            if note
        )
    if block.kind == "image":
        return _add_image(document, bytes(block.content))
    if block.kind == "math":
        return _add_math(document, str(block.content))
    if block.kind == "markdown":
        for markdown_block in parse_markdown(str(block.content)):
            _render_markdown_block(document, markdown_block)
        return CONTENT_HEIGHT_PT
    text = str(block.content).replace("\r\n", "\n").removesuffix("\n")
    _add_output_panel(document, text, block.kind)
    return 12 + sum(
        max(1, ceil(len(line.expandtabs(4)) / CODE_COLUMNS)) * BOTANICAL.output_leading_pt
        for line in text.split("\n")
    )


def _add_output_panel(document: Document, text: str, kind: str) -> None:
    background = {
        "warning": BOTANICAL.warning_background,
        "error": BOTANICAL.error_background,
    }.get(kind, BOTANICAL.output_background)
    table = document.add_table(rows=1, cols=1)
    table.style = "Normal Table"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    _set_fixed_table_layout(table, [CONTENT_WIDTH_IN * 72])
    table.columns[0].width = Inches(CONTENT_WIDTH_IN)
    cell = table.cell(0, 0)
    cell.width = Inches(CONTENT_WIDTH_IN)
    lines = text.split("\n") if text else [""]
    if len(lines) <= 6 and len(text) <= 4 * CODE_COLUMNS:
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    _shade_cell(cell, background)
    _set_cell_margins(cell, top=120, bottom=120, start=180, end=180)
    if kind in {"warning", "error"}:
        _set_cell_borders(cell, {"left": BOTANICAL.terracotta})
    for index, line in enumerate(lines):
        paragraph = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.widow_control = False
        _minimum_leading(paragraph, BOTANICAL.output_leading_pt)
        run = paragraph.add_run(line)
        _style_run(run, family=BOTANICAL.code_font, size=BOTANICAL.output_size_pt)


_DOCX_ALIGNMENTS = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
}


def _add_table(
    document: Document,
    values: list[list[str]],
    *,
    markdown: bool = False,
    header_rows: int = 1,
    alignments: tuple[str | None, ...] | None = None,
    references: References | None = None,
) -> float:
    if not values or not values[0]:
        raise UnsupportedOutputError("Saved table output contains no rows.")
    table = document.add_table(rows=len(values), cols=len(values[0]))
    table.style = "Normal Table"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    widths_pt = table_column_widths(values, CONTENT_WIDTH_IN * 72, header_rows=header_rows)
    col_alignments = table_column_alignments(
        values, header_rows=header_rows, explicit=alignments
    )
    _set_fixed_table_layout(table, widths_pt)
    for column, width_pt in zip(table.columns, widths_pt, strict=True):
        column.width = Pt(width_pt)
    min_width = min(widths_pt)
    horizontal = round(min(BOTANICAL.table_cell_hpadding_pt, min_width / 6) * 20)
    vertical = round(BOTANICAL.table_cell_padding_pt * 20)
    height = 0.0
    for row_index, (row, word_row) in enumerate(zip(values, table.rows, strict=True)):
        is_header = row_index < header_rows
        if is_header:
            _set_repeat_table_header(word_row)
        row_height = 2 * BOTANICAL.table_cell_padding_pt + BOTANICAL.table_leading_pt * max(
            sum(
                max(1, ceil(len(line) / max(1, int(w_pt / 6) - 2)))
                for line in str(value).split("\n")
            )
            for value, w_pt in zip(row, widths_pt, strict=True)
        )
        if is_header or row_height < CONTENT_HEIGHT_PT * 0.45:
            word_row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        height += row_height
        for col_index, (value, cell, width_pt) in enumerate(
            zip(row, word_row.cells, widths_pt, strict=True)
        ):
            cell.width = Pt(width_pt)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            _set_cell_margins(
                cell, top=vertical, bottom=vertical, start=horizontal, end=horizontal,
            )
            _shade_cell(
                cell,
                BOTANICAL.forest
                if is_header
                else BOTANICAL.sage
                if (row_index - header_rows) % 2
                else BOTANICAL.ivory,
            )
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            if is_header:
                paragraph.paragraph_format.keep_with_next = True
            _minimum_leading(paragraph, BOTANICAL.table_leading_pt)
            if is_header:
                paragraph.alignment = _DOCX_ALIGNMENTS[col_alignments[col_index]]
            elif alignments and col_index < len(alignments) and alignments[col_index]:
                paragraph.alignment = _DOCX_ALIGNMENTS[str(alignments[col_index])]
            else:
                paragraph.alignment = (
                    WD_ALIGN_PARAGRAPH.RIGHT
                    if is_numeric(str(value))
                    else WD_ALIGN_PARAGRAPH.LEFT
                )
            if markdown:
                _add_markdown_runs(
                    paragraph, str(value), references=references,
                    math_width=max(24.0, width_pt - horizontal / 10),
                )
            else:
                paragraph.add_run(renderable_text(str(value)))
            for run in paragraph.runs:
                preserved_color = (
                    None
                    if is_header or run.font.color.rgb is None
                    else f"#{run.font.color.rgb}"
                )
                _style_run(
                    run,
                    color=BOTANICAL.ivory if is_header else (preserved_color or BOTANICAL.ink),
                    family=run.font.name or BOTANICAL.body_font,
                    size=(
                        BOTANICAL.table_size_pt
                        if run.font.name != BOTANICAL.code_font
                        else max(8.5, BOTANICAL.table_size_pt - 0.5)
                    ),
                )
                if is_header:
                    run.bold = True
            if not is_header:
                _set_cell_borders(cell, {"bottom": BOTANICAL.rule})
    return height


def _add_math(document: Document, expression: str) -> float:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(10)
    if (native := native_equation(expression, BOTANICAL.display_math_size_pt)) is not None:
        paragraph._p.append(native)
        return 3 * BOTANICAL.paragraph_leading_pt
    image = render_math_png(expression, size_pt=BOTANICAL.display_math_size_pt)
    with Image.open(BytesIO(image)) as formula:
        ratio = min(
            1.0,
            CONTENT_WIDTH_IN / (formula.width / MATH_RENDER_DPI),
            CONTENT_HEIGHT_PT / (formula.height * 72 / MATH_RENDER_DPI),
        )
        width = formula.width / MATH_RENDER_DPI * ratio
        height = formula.height / MATH_RENDER_DPI * ratio
    _minimum_leading(paragraph, max(BOTANICAL.paragraph_leading_pt, height * 72))
    picture = paragraph.add_run().add_picture(
        BytesIO(image), width=Inches(width), height=Inches(height)
    )
    picture._inline.docPr.set("descr", expression)
    return height * 72 + BOTANICAL.paragraph_leading_pt


def _add_inline_math(paragraph: object, expression: str, *, max_width: float) -> None:
    if (
        max_width >= 120
        and (native := native_equation(expression, BOTANICAL.inline_math_size_pt)) is not None
    ):
        paragraph._p.append(native)
        return
    image = render_math_png(expression, size_pt=BOTANICAL.inline_math_size_pt)
    with Image.open(BytesIO(image)) as formula:
        dpi_x, dpi_y = formula.info["dpi"]
        width = formula.width * 72 / dpi_x
        height = formula.height * 72 / dpi_y
    ratio = min(1.0, max_width / width, CONTENT_HEIGHT_PT / height)
    _minimum_leading(paragraph, BOTANICAL.paragraph_leading_pt)
    run = paragraph.add_run()
    picture = run.add_picture(
        BytesIO(image), width=Pt(width * ratio), height=Pt(height * ratio)
    )
    position = OxmlElement("w:position")
    position.set(qn("w:val"), str(round(-max(0, height * ratio - 8))))
    run._element.get_or_add_rPr().insert_element_before(position, "w:sz", "w:szCs")
    picture._inline.docPr.set("descr", expression)


def _add_image(
    document: Document,
    image_data: bytes,
    *,
    alt_text: str | None = None,
    indent_pt: float = 0,
) -> float:
    try:
        with Image.open(BytesIO(image_data)) as image:
            ratio = min(
                1.0,
                (CONTENT_WIDTH_IN * 72 - indent_pt) / image.width,
                BOTANICAL.figure_height_pt / image.height,
            )
            width = Inches(image.width / 72 * ratio)
            height = Inches(image.height / 72 * ratio)
    except (OSError, UnidentifiedImageError) as exc:
        raise UnsupportedOutputError(f"Cannot size saved image for DOCX: {exc}") from exc
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.left_indent = Pt(indent_pt)
    paragraph.paragraph_format.space_after = Pt(6)
    _minimum_leading(paragraph, max(BOTANICAL.paragraph_leading_pt, height.pt))
    picture = paragraph.add_run().add_picture(
        BytesIO(image_data), width=width, height=height
    )
    if alt_text:
        picture._inline.docPr.set("descr", alt_text)
    return height.pt + BOTANICAL.paragraph_leading_pt


def _shade_cell(cell: object, color: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), color.lstrip("#"))
    properties.insert_element_before(shading, "w:tcMar", "w:vAlign")


def _set_cell_margins(
    cell: object,
    *,
    top: int,
    bottom: int,
    start: int,
    end: int,
) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = OxmlElement("w:tcMar")
    for side, value in (("top", top), ("left", start), ("bottom", bottom), ("right", end)):
        element = OxmlElement(f"w:{side}")
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    properties.insert_element_before(margins, "w:vAlign")


def _set_cell_borders(
    cell: object,
    colors: dict[str, str],
) -> None:
    properties = cell._tc.get_or_add_tcPr()
    existing = properties.find(qn("w:tcBorders"))
    if existing is not None:
        properties.remove(existing)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{edge}")
        color = colors.get(edge)
        border.set(qn("w:val"), "single" if color else "nil")
        if color:
            border.set(qn("w:sz"), "10" if color == BOTANICAL.terracotta else "4")
            border.set(qn("w:color"), color.lstrip("#"))
        borders.append(border)
    properties.insert_element_before(borders, "w:shd", "w:tcMar", "w:vAlign")


def _set_fixed_table_layout(
    table: object,
    widths_pt: list[float],
    *,
    indent_pt: float = 0.0,
) -> None:
    tbl_pr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblInd"):
        existing = tbl_pr.find(qn(tag))
        if existing is not None:
            tbl_pr.remove(existing)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(round(sum(widths_pt) * 20)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.insert_element_before(
        tbl_w, "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:tblLayout"
    )
    if indent_pt:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_ind.set(qn("w:w"), str(round(indent_pt * 20)))
        tbl_ind.set(qn("w:type"), "dxa")
        tbl_pr.insert_element_before(tbl_ind, "w:tblBorders", "w:tblLayout", "w:tblCellMar")
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.insert_element_before(layout, "w:tblCellMar", "w:tblLook")
    grid = table._tbl.tblGrid
    for existing_col in list(grid):
        grid.remove(existing_col)
    for width_pt in widths_pt:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(round(width_pt * 20)))
        grid.append(col)


def _set_repeat_table_header(row: object) -> None:
    properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    properties.append(repeat)


def _style_run(
    run: object,
    *,
    color: str = BOTANICAL.ink,
    family: str,
    size: float = BOTANICAL.body_size_pt,
) -> None:
    run.font.name = family
    run.font.size = Pt(size)
    run.font.color.rgb = _rgb(color)
    _set_run_fonts(run._element.get_or_add_rPr(), family)


def _set_run_fonts(properties: object, family: str) -> None:
    fonts = properties.get_or_add_rFonts()
    for font_slot in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{font_slot}"), family)
    for theme_slot in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{theme_slot}"), None)


def _minimum_leading(style_or_paragraph: object, points: float) -> None:
    formatting = style_or_paragraph.paragraph_format
    formatting.line_spacing = Pt(points)
    formatting.line_spacing_rule = WD_LINE_SPACING.AT_LEAST


def _rgb(value: str) -> RGBColor:
    stripped = value.lstrip("#")
    return RGBColor.from_string(stripped.upper())
