"""Locally recover saved HTML table text, row spans and header rows."""

from dataclasses import dataclass
from html.parser import HTMLParser

from satypdf.errors import UnsupportedOutputError

MAX_TABLE_CELLS = 250_000


@dataclass(frozen=True)
class HtmlTable:
    rows: list[list[str]]
    header_rows: int
    before: str
    after: str


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[HtmlTable] = []
        self._start_table()
        self.ignored: str | None = None
        self.active_content = False

    def _start_table(self) -> None:
        self.rows: list[list[tuple[str, int, int]]] = []
        self.headers: list[bool] = []
        self.before: list[str] = []
        self.after: list[str] = []
        self.in_table = False
        self.seen_table = False
        self.in_header = False
        self.in_caption = False
        self.row: list[tuple[str, int, int]] | None = None
        self.cell: list[str] | None = None
        self.span = (1, 1)
        self.only_headers = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.ignored:
            return
        if tag in {"style", "script"}:
            self.ignored = tag
            self.active_content |= tag == "script"
        elif tag in {"iframe", "object", "embed", "video", "audio", "canvas", "img", "svg"}:
            self.active_content = True
        elif tag == "table":
            if self.in_table:
                raise UnsupportedOutputError("Saved HTML contains nested tables.")
            if self.seen_table:
                self.tables.append(_table_from(self))
                self._start_table()
            self.seen_table = self.in_table = True
        elif self.in_table and tag == "thead":
            self.in_header = True
        elif self.in_table and tag == "caption":
            self.in_caption = True
        elif self.in_table and tag == "tr":
            if self.row is not None:
                raise UnsupportedOutputError("Saved HTML table has an unclosed row.")
            self.row = []
            self.only_headers = True
        elif tag in {"th", "td"} and self.row is not None:
            if self.cell is not None:
                raise UnsupportedOutputError("Saved HTML table has an unclosed cell.")
            self.cell = []
            self.only_headers &= tag == "th"
            options = dict(attrs)
            self.span = (_span(options.get("rowspan")), _span(options.get("colspan")))
        elif tag in {"br", "p", "div", "li", "pre", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.handle_data("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.ignored:
            if tag == self.ignored:
                self.ignored = None
            return
        if tag in {"th", "td"} and self.row is not None and self.cell is not None:
            value = "\n".join(" ".join(line.split()) for line in "".join(self.cell).split("\n"))
            self.row.append((value.strip(), *self.span))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.cell is not None:
                raise UnsupportedOutputError("Saved HTML table has an unclosed cell.")
            self.rows.append(self.row)
            self.headers.append(self.in_header or (self.only_headers and bool(self.row)))
            self.row = None
        elif tag == "thead":
            self.in_header = False
        elif tag == "caption":
            self.in_caption = False
            self.before.append("\n")
        elif tag == "table":
            self.in_table = False
        elif tag in {"p", "div", "li", "pre", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.handle_data("\n")

    def handle_data(self, data: str) -> None:
        if self.ignored:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif not self.seen_table or self.in_caption:
            self.before.append(data)
        elif not self.in_table:
            self.after.append(data)
        elif data.strip():
            raise UnsupportedOutputError("Saved HTML table contains text outside its cells.")


def _span(value: str | None) -> int:
    try:
        count = int(value) if value is not None else 1
    except ValueError as exc:
        raise UnsupportedOutputError("Saved HTML table has an invalid cell span.") from exc
    if not 1 <= count <= 1000:
        raise UnsupportedOutputError("Saved HTML table cell span is out of range.")
    return count


def parse_saved_html(source: str) -> list[HtmlTable] | str:
    parser = TableParser()
    parser.feed(source)
    parser.close()
    if parser.active_content:
        raise UnsupportedOutputError(
            "Saved HTML includes executable or embedded media content. "
            "Save a static image or a plain HTML table in the notebook."
        )
    if not parser.seen_table:
        return _notes(parser.before)
    return [*parser.tables, _table_from(parser)]


def _notes(parts: list[str]) -> str:
    return "\n".join(line.strip() for line in "".join(parts).splitlines() if line.strip())


def _table_from(parser: TableParser) -> HtmlTable:
    if parser.in_table or parser.row is not None or not parser.rows:
        raise UnsupportedOutputError("Saved HTML table is empty or incomplete.")

    positions: dict[tuple[int, int], str] = {}
    width = 0
    height = len(parser.rows)
    for row, cells in enumerate(parser.rows):
        column = 0
        for text, rowspan, colspan in cells:
            while (row, column) in positions:
                column += 1
            if row + rowspan > height:
                raise UnsupportedOutputError("Saved HTML table cell spans unavailable rows.")
            width = max(width, column + colspan)
            if height * width > MAX_TABLE_CELLS:
                raise UnsupportedOutputError("Saved HTML table exceeds the supported grid size.")
            for y in range(row, row + rowspan):
                for x in range(column, column + colspan):
                    if (y, x) in positions:
                        raise UnsupportedOutputError("Saved HTML table has overlapping cells.")
                    positions[y, x] = text if (y, x) == (row, column) else ""
            column += colspan
    if not width:
        raise UnsupportedOutputError("Saved HTML table contains no cells.")
    headers = next((i for i, header in enumerate(parser.headers) if not header), len(parser.rows))
    return HtmlTable(
        [[positions.get((r, c), "") for c in range(width)] for r in range(len(parser.rows))],
        headers,
        _notes(parser.before),
        _notes(parser.after),
    )
