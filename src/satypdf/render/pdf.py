"""Publication-oriented ReportLab renderer for saved notebooks."""

import hashlib
from html import escape
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfdoc import PDFString
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    HRFlowable,
    Image,
    KeepTogether,
    LongTable,
    PageTemplate,
    Spacer,
    Table,
    TableStyle,
)

from satypdf.design.markdown import MarkdownBlock, parse_markdown
from satypdf.design.markup import markdown_inline
from satypdf.design.math import MATH_RENDER_DPI, render_math_png
from satypdf.design.outputs import OutputBlock, classify_output
from satypdf.design.presentation import (
    attachment_image,
    content_location,
    document_markdown,
    is_numeric,
    resolve_output,
    table_bands,
)
from satypdf.design.syntax import CodeSpan, code_lines, code_wrap_indent
from satypdf.design.tokens import BOTANICAL
from satypdf.design.typography import register_pdf_fonts
from satypdf.errors import UnsupportedOutputError
from satypdf.extraction import ExtractedNotebook, NotebookCell
from satypdf.render.pdf_text import SearchableParagraph as Paragraph

PAGE_WIDTH = BOTANICAL.page_width_in * inch
PAGE_HEIGHT = BOTANICAL.page_height_in * inch
CONTENT_WIDTH = PAGE_WIDTH - (BOTANICAL.margin_left_in + BOTANICAL.margin_right_in) * inch
FRAME_HEIGHT = PAGE_HEIGHT - (BOTANICAL.margin_top_in + BOTANICAL.margin_bottom_in) * inch


def _styles() -> dict[str, ParagraphStyle]:
    register_pdf_fonts()
    base = getSampleStyleSheet()["BodyText"]
    return {
        "title": ParagraphStyle(
            "BotanicalTitle",
            parent=base,
            fontName=BOTANICAL.heading_font,
            fontSize=BOTANICAL.title_size_pt,
            leading=BOTANICAL.title_leading_pt,
            textColor=colors.HexColor(BOTANICAL.forest),
            spaceAfter=BOTANICAL.title_after_pt,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "BotanicalBody",
            parent=base,
            fontName=BOTANICAL.body_font,
            fontSize=BOTANICAL.body_size_pt,
            leading=BOTANICAL.paragraph_leading_pt,
            textColor=colors.HexColor(BOTANICAL.ink),
            spaceAfter=7,
            autoLeading="max",
            splitLongWords=True,
        ),
        **{
            f"heading{level}": ParagraphStyle(
                f"BotanicalHeading{level}",
                parent=base,
                fontName=(BOTANICAL.heading_font if level < 3 else "Botanical Sans-Bold"),
                fontSize=size,
                leading=leading,
                textColor=colors.HexColor(BOTANICAL.forest),
                spaceBefore=before,
                spaceAfter=after,
                keepWithNext=True,
                autoLeading="max",
            )
            for level, (size, leading, before, after) in enumerate(BOTANICAL.headings, 1)
        },
        "code": ParagraphStyle(
            "BotanicalCode",
            parent=base,
            fontName=BOTANICAL.code_font,
            fontSize=BOTANICAL.code_size_pt,
            leading=BOTANICAL.code_leading_pt,
            textColor=colors.HexColor(BOTANICAL.ink),
            splitLongWords=True,
            wordWrap="CJK",
        ),
        "line_number": ParagraphStyle(
            "BotanicalLineNumber",
            parent=base,
            fontName=BOTANICAL.code_font,
            fontSize=BOTANICAL.line_number_size_pt,
            leading=BOTANICAL.code_leading_pt,
            textColor=colors.HexColor(BOTANICAL.muted),
            alignment=TA_RIGHT,
        ),
        "output": ParagraphStyle(
            "BotanicalOutput",
            parent=base,
            fontName=BOTANICAL.code_font,
            fontSize=BOTANICAL.output_size_pt,
            leading=BOTANICAL.output_leading_pt,
            textColor=colors.HexColor(BOTANICAL.ink),
            splitLongWords=True,
        ),
        "table": ParagraphStyle(
            "BotanicalTable",
            parent=base,
            fontName=BOTANICAL.body_font,
            fontSize=BOTANICAL.table_size_pt,
            leading=BOTANICAL.table_leading_pt,
            textColor=colors.HexColor(BOTANICAL.ink),
            splitLongWords=True,
        ),
        "table_header": ParagraphStyle(
            "BotanicalTableHeader",
            parent=base,
            fontName="Botanical Sans-Bold",
            fontSize=BOTANICAL.table_size_pt,
            leading=BOTANICAL.table_leading_pt,
            textColor=colors.HexColor(BOTANICAL.ivory),
            splitLongWords=True,
        ),
        "quote": ParagraphStyle(
            "BotanicalQuote",
            parent=base,
            fontName="Botanical Serif-Italic",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor(BOTANICAL.forest),
            leftIndent=6,
        ),
        "label": ParagraphStyle(
            "BotanicalOutputLabel",
            parent=base,
            fontName=BOTANICAL.code_font,
            fontSize=BOTANICAL.label_size_pt,
            leading=BOTANICAL.label_leading_pt,
            textColor=colors.HexColor(BOTANICAL.muted),
            spaceAfter=3,
            keepWithNext=True,
        ),
    }


class KeepHeadingWithStart(KeepTogether):
    """Keep a heading with the start of content that needs several pages."""

    def split(self, avail_width: float, avail_height: float) -> list[Flowable]:
        if getattr(self, "_wrapInfo", None) != (avail_width, avail_height):
            self.wrap(avail_width, avail_height)
        if self._H > FRAME_HEIGHT and len(self._content) > 1:
            remaining = avail_height
            for item in self._content[:-1]:
                remaining -= (
                    item.wrapOn(self.canv, avail_width, avail_height)[1]
                    + item.getSpaceBefore()
                    + item.getSpaceAfter()
                )
            last = self._content[-1]
            if remaining > last.getSpaceBefore():
                remaining -= last.getSpaceBefore()
                if last.splitOn(self.canv, avail_width, remaining):
                    return self._content[:]
        return super().split(avail_width, avail_height)


class BotanicalDocument(BaseDocTemplate):
    def __init__(self, path: Path, title: str) -> None:
        super().__init__(
            str(path),
            pagesize=(PAGE_WIDTH, PAGE_HEIGHT),
            leftMargin=BOTANICAL.margin_left_in * inch,
            rightMargin=BOTANICAL.margin_right_in * inch,
            topMargin=BOTANICAL.margin_top_in * inch,
            bottomMargin=BOTANICAL.margin_bottom_in * inch,
            title=title,
            author="",
            keepTogetherClass=KeepHeadingWithStart,
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="botanical-content",
        )
        self.addPageTemplates(
            PageTemplate(id="botanical", frames=[frame], onPage=self._draw_page)
        )

    def _draw_page(self, canvas: object, document: object) -> None:
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(BOTANICAL.ivory))
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        canvas.setFont(BOTANICAL.body_font, 8)
        canvas.setFillColor(colors.HexColor(BOTANICAL.muted))
        canvas.drawCentredString(PAGE_WIDTH / 2, BOTANICAL.footer_in * inch, str(document.page))
        canvas.restoreState()


def render_pdf(notebook: ExtractedNotebook, destination: str | Path) -> Path:
    """Render saved notebook cells and outputs as a paginated Botanical PDF."""
    register_pdf_fonts()
    output_path = Path(destination).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    title, promoted_title, markdown = document_markdown(notebook)
    styles = _styles()
    with TemporaryDirectory(prefix="satypdf-math-") as directory:
        math_directory = Path(directory)
        story: list[Flowable] = []
        if not promoted_title:
            story.append(Paragraph(escape(title), styles["title"]))

        for index, cell in enumerate(notebook.cells):
            if cell.cell_type == "markdown":
                with content_location(index + 1):
                    story.extend(_markdown_cell(cell, markdown[index], styles, math_directory))
            elif cell.cell_type == "raw":
                with content_location(index + 1):
                    story.append(_code_table(cell.source, "text", styles))
            elif cell.cell_type == "code":
                with content_location(index + 1):
                    code_flows = _code_cell(cell, notebook.language, styles)
                output_flows = []
                display_label_used = False
                for output_index, output in enumerate(cell.outputs, 1):
                    is_display = output["output_type"] in {"display_data", "execute_result"}
                    execution = cell.execution_count if cell.execution_count is not None else " "
                    output_label = None
                    if is_display and not display_label_used:
                        output_label = f"Out&nbsp;[{execution}]"
                        display_label_used = True
                    output_flows.append(Spacer(1, 5))
                    with content_location(index + 1, output_index):
                        block = resolve_output(classify_output(output), output)
                        output_flows.extend(
                            _output_block(block, styles, math_directory, output_label=output_label)
                        )
                cell_flows = [*code_flows, *output_flows]
                short_code = len(cell.source.splitlines()) <= 14
                if short_code and _flowables_fit_page(cell_flows):
                    story.append(KeepTogether(cell_flows))
                else:
                    if short_code and _flowables_fit_page(code_flows):
                        story.append(KeepTogether(code_flows))
                    else:
                        story.extend(code_flows)
                    story.extend(output_flows)
                # A style gap collapses at a page boundary.
                cell_flows[-1].spaceAfter = BOTANICAL.cell_spacing_pt

        document = BotanicalDocument(output_path, title)
        document.build(story)
    return output_path


def _flowables_fit_page(flowables: list[Flowable]) -> bool:
    height = sum(
        flowable.wrap(CONTENT_WIDTH, FRAME_HEIGHT)[1]
        + flowable.getSpaceBefore()
        + flowable.getSpaceAfter()
        for flowable in flowables
    )
    return height <= FRAME_HEIGHT


def _markdown_cell(
    cell: NotebookCell,
    blocks: list[MarkdownBlock],
    styles: dict[str, ParagraphStyle],
    math_directory: Path,
) -> list[Flowable]:
    flowables: list[Flowable] = []
    for block in blocks:
        if block.kind == "attachment":
            flowables.extend(
                [_image_flowable(
                    attachment_image(cell, str(block.content)),
                    max_width=CONTENT_WIDTH,
                    alt_text=block.alt_text,
                )]
            )
        else:
            flowables.extend(_markdown_block(block, styles, math_directory))
    return flowables


def _markdown_block(
    block: MarkdownBlock,
    styles: dict[str, ParagraphStyle],
    math_directory: Path,
) -> list[Flowable]:
    if block.kind in {"heading", "title"}:
        level = min(max(block.level, 1), 3)
        return [
            Paragraph(
                markdown_inline(
                    str(block.content),
                    math_image=lambda expression: _inline_math_markup(
                        expression, math_directory
                    ),
                ),
                styles["title" if block.kind == "title" else f"heading{level}"],
            )
        ]
    if block.kind == "paragraph":
        return [
            Paragraph(
                markdown_inline(
                    str(block.content),
                    math_image=lambda expression: _inline_math_markup(
                        expression, math_directory
                    ),
                ),
                styles["body"],
            )
        ]
    if block.kind == "quote":
        quote = Table(
            [[
                Paragraph(
                    markdown_inline(
                        str(block.content),
                        math_image=lambda expression: _inline_math_markup(
                            expression, math_directory
                        ),
                    ),
                    styles["quote"],
                )
            ]],
            colWidths=[CONTENT_WIDTH],
            splitInRow=1,
        )
        quote.setStyle(
            TableStyle(
                [
                    ("LINEBEFORE", (0, 0), (0, -1), 1, colors.HexColor(BOTANICAL.terracotta)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        quote.spaceAfter = 9
        return [quote]
    if block.kind == "list":
        return [
            Paragraph(
                f'<font color="{BOTANICAL.muted}">{index + block.level if block.level else "•"}'
                f'{"." if block.level else ""}</font>&nbsp;&nbsp;'
                f"{markdown_inline(str(item), math_image=lambda expression: _inline_math_markup(expression, math_directory))}",
                ParagraphStyle(
                    "BotanicalListItem",
                    parent=styles["body"],
                    leftIndent=12,
                    firstLineIndent=-12,
                    spaceAfter=3,
                ),
            )
            for index, item in enumerate(block.content)
        ]
    if block.kind == "table":
        return [
            _table(band, styles, math_directory=math_directory)
            for band in table_bands(block.content)
        ]
    if block.kind in {"code", "literal"}:
        return [_code_table(str(block.content), block.language or "text", styles)]
    if block.kind == "math":
        return [_math_image(str(block.content), max_width=CONTENT_WIDTH)]
    if block.kind == "attachment":
        raise UnsupportedOutputError(
            "Markdown image attachments must be attached to their source cell."
        )
    if block.kind == "rule":
        return [
            HRFlowable(
                width="100%",
                thickness=0.6,
                color=colors.HexColor(BOTANICAL.rule),
                spaceBefore=5,
                spaceAfter=10,
            )
        ]
    raise UnsupportedOutputError(f"Cannot render Markdown block {block.kind!r}.")


def _code_cell(
    cell: NotebookCell,
    language: str,
    styles: dict[str, ParagraphStyle],
) -> list[Flowable]:
    return [
        Paragraph(
            f"In&nbsp;[{cell.execution_count if cell.execution_count is not None else ' '}]",
            styles["label"],
        ),
        _code_table(cell.source, language, styles),
    ]


def _code_table(
    source: str,
    language: str,
    styles: dict[str, ParagraphStyle],
) -> LongTable:
    lines = code_lines(source, language)
    rows = []
    gutter = max(28, 11 + len(str(len(lines))) * BOTANICAL.line_number_size_pt * 0.6)
    for number, spans in enumerate(lines, start=1):
        plain = "".join(span.text for span in spans)
        indent = code_wrap_indent(plain)
        code = styles["code"]
        if indent:
            code = ParagraphStyle("WrappedCode", parent=code, leftIndent=indent, firstLineIndent=-indent)
        content = _code_markup(spans)
        rows.append(
            [
                Paragraph(str(number), styles["line_number"]),
                Paragraph(content or "&#160;", code),
            ]
        )
    table = LongTable(
        rows,
        colWidths=[gutter, CONTENT_WIDTH - gutter],
        repeatRows=0,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(BOTANICAL.code_background)),
                ("BOX", (0, 0), (-1, -1), 0.45, colors.HexColor(BOTANICAL.rule)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, -1), 6),
                ("RIGHTPADDING", (0, 0), (0, -1), 5),
                ("LEFTPADDING", (1, 0), (1, -1), 6),
                ("RIGHTPADDING", (1, 0), (1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, 0), BOTANICAL.code_padding_pt),
                ("BOTTOMPADDING", (0, -1), (-1, -1), BOTANICAL.code_padding_pt),
            ]
        )
    )
    return table


def _code_markup(spans: list[CodeSpan]) -> str:
    parts = []
    column = 0
    for span in spans:
        text = (" " * (column % 4) + span.text).expandtabs(4)[column % 4 :]
        column += len(text)
        value = escape(text).replace(" ", "&#160;")
        styles = [f'color="{span.color}"']
        if span.bold:
            styles.append('name="Botanical Mono-Bold"')
        else:
            styles.append('name="Botanical Mono"')
        formatted = f"<font {' '.join(styles)}>{value}</font>"
        parts.append(f"<i>{formatted}</i>" if span.italic else formatted)
    return "".join(parts)


def _output_block(
    block: OutputBlock,
    styles: dict[str, ParagraphStyle],
    math_directory: Path,
    *,
    output_label: str | None,
) -> list[Flowable]:
    flowables: list[Flowable]
    if block.kind == "tables":
        flowables = [
            item for table in block.content
            for item in _output_block(
                OutputBlock("table", table, block.label), styles, math_directory, output_label=None
            )
        ]
    elif block.kind == "table":
        table = block.content
        flowables = []
        if table.before:
            note = Paragraph(escape(table.before).replace("\n", "<br/>"), styles["body"])
            note.keepWithNext = True
            flowables.append(note)
        flowables.extend(
            _table(band, styles, header_rows=table.header_rows)
            for band in table_bands(table.rows)
        )
        if table.after:
            flowables.append(
                Paragraph(escape(table.after).replace("\n", "<br/>"), styles["body"])
            )
    elif block.kind == "image":
        flowables = [_image_flowable(bytes(block.content), max_width=CONTENT_WIDTH)]
    elif block.kind == "math":
        flowables = [_math_image(str(block.content), max_width=CONTENT_WIDTH)]
    elif block.kind == "markdown":
        flowables = [
            flowable
            for item in parse_markdown(str(block.content))
            for flowable in _markdown_block(item, styles, math_directory)
        ]
    else:
        flowables = [
            _text_panel(str(block.content), block.kind, styles)
        ]
    if output_label is not None:
        flowables.insert(0, Paragraph(output_label, styles["label"]))
    return flowables


def _text_panel(
    text: str,
    kind: str,
    styles: dict[str, ParagraphStyle],
) -> Table:
    background = {
        "warning": BOTANICAL.warning_background,
        "error": BOTANICAL.error_background,
    }.get(kind, BOTANICAL.output_background)
    markup = (
        escape(text.replace("\r\n", "\n").removesuffix("\n").expandtabs(4))
        .replace(" ", "&#160;")
        .replace("\n", "<br/>")
    )
    panel = Table(
        [[Paragraph(markup or "&#160;", styles["output"])]],
        colWidths=[CONTENT_WIDTH],
        splitInRow=1,
    )
    panel.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(background)),
                *(
                    [("LINEBEFORE", (0, 0), (0, -1), 1, colors.HexColor(BOTANICAL.terracotta))]
                    if kind in {"warning", "error"} else []
                ),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return panel


def _table(
    values: list[list[str]],
    styles: dict[str, ParagraphStyle],
    *,
    math_directory: Path | None = None,
    header_rows: int = 1,
) -> LongTable:
    if not values or not values[0]:
        raise UnsupportedOutputError("Saved table output contains no rows.")
    if any(len(row) != len(values[0]) for row in values):
        raise UnsupportedOutputError("Saved table contains inconsistent row widths.")
    widths = [CONTENT_WIDTH / len(values[0])] * len(values[0])
    padding = min(BOTANICAL.table_cell_padding_pt, widths[0] / 7)
    if math_directory is None:
        inline_math = None
    else:
        inline_math = lambda expression: _inline_math_markup(
            expression, math_directory, max_width=widths[0] - 2 * padding
        )
    right = ParagraphStyle("BotanicalNumeric", parent=styles["table"], alignment=TA_RIGHT)
    rows = []
    for row_index, row in enumerate(values):
        style = styles["table_header"] if row_index < header_rows else styles["table"]
        rows.append(
            [
                Paragraph(
                    markdown_inline(str(value), math_image=inline_math)
                    if math_directory is not None
                    else escape(str(value)).replace("\n", "<br/>"),
                    right if row_index >= header_rows and is_numeric(value) else style,
                )
                for value in row
            ]
        )
    table = LongTable(
        rows,
        colWidths=widths,
        repeatRows=header_rows,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT",
    )
    style_commands: list[tuple[object, ...]] = [
        *(
            [("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor(BOTANICAL.forest))]
            if header_rows else []
        ),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), padding),
        ("RIGHTPADDING", (0, 0), (-1, -1), padding),
        ("TOPPADDING", (0, 0), (-1, -1), BOTANICAL.table_cell_padding_pt),
        ("BOTTOMPADDING", (0, 0), (-1, -1), BOTANICAL.table_cell_padding_pt),
    ]
    for row_index in range(header_rows, len(values)):
        style_commands.append(
            (
                "LINEBELOW",
                (0, row_index),
                (-1, row_index),
                0.35,
                colors.HexColor(BOTANICAL.rule),
            )
        )
        if (row_index - header_rows) % 2:
            style_commands.append(
                (
                    "BACKGROUND",
                    (0, row_index),
                    (-1, row_index),
                    colors.HexColor(BOTANICAL.sage),
                )
            )
    table.setStyle(TableStyle(style_commands))
    table.spaceAfter = 8
    return table


class NotebookImage(Image):
    def __init__(self, data: bytes, description: str | None = None) -> None:
        super().__init__(BytesIO(data))
        self.description = description

    def draw(self) -> None:
        if not self.description:
            super().draw()
            return
        alt = PDFString(self.description).format(self.canv._doc).decode("latin-1")
        self.canv.addLiteral(f"/Figure << /Alt {alt} >> BDC")
        super().draw()
        self.canv.addLiteral("EMC")


def _image_flowable(
    image_data: bytes, *, max_width: float, alt_text: str | None = None
) -> Image:
    image = NotebookImage(image_data, alt_text)
    max_height = BOTANICAL.figure_height_pt
    ratio = min(1.0, max_width / image.imageWidth, max_height / image.imageHeight)
    image.drawWidth = image.imageWidth * ratio
    image.drawHeight = image.imageHeight * ratio
    image.hAlign = "CENTER"
    image.spaceAfter = 8
    return image


def _math_image(expression: str, *, max_width: float) -> Image:
    image_data = render_math_png(expression, size_pt=BOTANICAL.display_math_size_pt)
    with PILImage.open(BytesIO(image_data)) as formula:
        dpi_x, dpi_y = formula.info.get(
            "dpi", (MATH_RENDER_DPI, MATH_RENDER_DPI)
        )
        width = formula.width * 72 / dpi_x
        height = formula.height * 72 / dpi_y
    ratio = min(1.0, max_width / width, FRAME_HEIGHT / height)
    image = NotebookImage(image_data, expression)
    image.drawWidth = width * ratio
    image.drawHeight = height * ratio
    image.hAlign = "CENTER"
    image.spaceBefore = 4
    image.spaceAfter = 8
    return image


def _inline_math_markup(
    expression: str, directory: Path, *, max_width: float = CONTENT_WIDTH
) -> str:
    image = render_math_png(expression, size_pt=BOTANICAL.inline_math_size_pt)
    name = hashlib.sha256(expression.encode("utf-8")).hexdigest()[:20]
    path = directory / f"{name}.png"
    if not path.exists():
        path.write_bytes(image)
    with PILImage.open(BytesIO(image)) as formula:
        dpi_x, dpi_y = formula.info["dpi"]
        width = formula.width * 72 / dpi_x
        height = formula.height * 72 / dpi_y
    ratio = min(1.0, max_width / width, FRAME_HEIGHT / height)
    return (
        f'<img src="{escape(str(path), quote=True)}" '
        f'width="{width * ratio:.2f}" height="{height * ratio:.2f}" valign="middle"/>'
    )


