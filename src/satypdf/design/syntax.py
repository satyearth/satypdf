"""Pygments-based syntax spans for PDF and editable DOCX code blocks."""

from collections.abc import Iterator
from dataclasses import dataclass

from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, Operator, String
from pygments.util import ClassNotFound

from satypdf.design.tokens import BOTANICAL


@dataclass(frozen=True)
class CodeSpan:
    text: str
    color: str
    bold: bool
    italic: bool


def code_wrap_indent(line: str) -> float:
    expanded = line.expandtabs(4)
    return min(24, len(expanded) - len(expanded.lstrip(" "))) * BOTANICAL.code_size_pt * 0.6


def syntax_spans(source: str, language: str = "python") -> Iterator[CodeSpan]:
    """Return escaped-ready, theme-colored spans without executing source."""
    try:
        lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        lexer = TextLexer(stripnl=False, ensurenl=False)

    for _, token, value in lexer.get_tokens_unprocessed(source):
        color = BOTANICAL.ink
        bold = (
            token in Keyword
            or token in Operator.Word
            or token in Name.Function
            or token in Name.Class
        )
        italic = False
        if token in Comment:
            color = BOTANICAL.muted
        elif token in String:
            color = BOTANICAL.inline_code_color
        elif bold or token in Name.Builtin or token in Name.Decorator:
            color = BOTANICAL.forest
        elif token in Number:
            color = "#795E39"
        yield CodeSpan(
            text=value,
            color=color,
            bold=bold,
            italic=italic,
        )


def code_lines(source: str, language: str = "python") -> list[list[CodeSpan]]:
    """Split highlighted code into display lines while retaining empty lines."""
    lines: list[list[CodeSpan]] = [[]]
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    for span in syntax_spans(source, language):
        parts = span.text.split("\n")
        for index, part in enumerate(parts):
            if part:
                lines[-1].append(
                    CodeSpan(part, span.color, span.bold, span.italic)
                )
            if index < len(parts) - 1:
                lines.append([])
    if source.endswith("\n") and lines[-1] == []:
        lines.pop()
    return lines or [[]]
