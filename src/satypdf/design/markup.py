"""Small, deterministic Markdown and math-text presentation helpers."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

from satypdf.design.tokens import BOTANICAL

_MATH_END = re.compile(r"\\[^\n]|\$|\n")
_CURRENCY_PUNCTUATION = re.compile(r"\d[\d,.]*[,.:;!?]$")
References = dict[str, Any]


def _inline_math(state: StateInline, silent: bool) -> bool:
    start, limit = state.pos, state.posMax
    text = state.src
    if (
        text[start] != "$" or start + 1 >= limit
        or text[start + 1] == "$" or text[start + 1].isspace()
    ):
        return False
    for marker in _MATH_END.finditer(text, start + 1, limit):
        if marker[0].startswith("\\"):
            continue
        end = marker.start()
        formula = text[start + 1:end]
        if (
            marker[0] != "$" or not formula or formula[-1].isspace()
            or (end + 1 < limit and text[end + 1].isdigit())
            or _CURRENCY_PUNCTUATION.fullmatch(formula)
        ):
            return False
        if not silent:
            state.push("notebook_inline_math", "", 0).content = formula
        state.pos = end + 1
        return True
    return False


_INLINE = MarkdownIt("commonmark", {"html": False})
_INLINE.inline.ruler.before("escape", "notebook_inline_math", _inline_math)


@dataclass(frozen=True)
class InlineSpan:
    text: str
    kind: str = "text"
    bold: bool = False
    italic: bool = False
    linked: bool = False


def inline_spans(source: str, references: References | None = None) -> list[InlineSpan]:
    """Parse inline content once for both renderers, with passive links."""
    spans: list[InlineSpan] = []
    bold = italic = 0
    target = ""
    for token in _INLINE.parseInline(source, {"references": references or {}})[0].children:
        kind = token.type
        if kind in {"strong_open", "strong_close"}:
            bold += token.nesting
        elif kind in {"em_open", "em_close"}:
            italic += token.nesting
        elif kind == "link_open":
            target = str(token.attrGet("href") or "")
        elif kind == "link_close":
            if target:
                spans.append(InlineSpan(f" ({target})", "destination"))
            target = ""
        else:
            text = "\n" if kind in {"softbreak", "hardbreak"} else token.content
            if kind == "image":
                url = token.attrGet("src")
                text = f"{text} ({url})" if url else text
            spans.append(InlineSpan(text, kind, bool(bold), bool(italic), bool(target)))
    return spans


def markdown_inline(
    source: str,
    *,
    math_image: Callable[[str], str] | None = None,
    code_size_pt: float = BOTANICAL.inline_code_size_pt,
    references: References | None = None,
) -> str:
    """Convert common inline Markdown to safe ReportLab paragraph markup."""
    chunks: list[str] = []
    for span in inline_spans(source, references):
        value = escape(span.text).replace("\n", "<br/>")
        if span.kind == "code_inline":
            value = (
                f'<font name="{BOTANICAL.code_font}" size="{code_size_pt:.1f}" '
                f'color="{BOTANICAL.inline_code_color}">'
                f"{value}</font>"
            )
        elif span.kind == "notebook_inline_math":
            value = math_image(span.text) if math_image is not None else (
                f'<font name="Botanical Serif-Italic" color="{BOTANICAL.forest}">{value}</font>'
            )
        elif span.kind == "destination":
            value = f'<font color="{BOTANICAL.muted}">{value}</font>'
        if span.bold and span.kind != "code_inline":
            value = f"<b>{value}</b>"
        if span.italic and span.kind != "code_inline":
            value = f"<i>{value}</i>"
        if span.linked:
            value = f"<u>{value}</u>"
        chunks.append(value)
    return "".join(chunks)
