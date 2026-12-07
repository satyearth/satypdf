"""Small, deterministic Markdown and math-text presentation helpers."""

import re
from collections.abc import Callable
from html import escape

from satypdf.design.tokens import BOTANICAL

INLINE_MARKUP = re.compile(
    r"(`[^`]+`|\*\*.+?\*\*|(?<!\*)\*[^*]+\*(?!\*)|"
    r"(?<!_)_[^_]+_(?!_)|\[[^\]]+\]\([^)]+\)|\$[^$]+\$)"
)


def markdown_inline(
    source: str,
    *,
    math_image: Callable[[str], str] | None = None,
    code_size_pt: float = BOTANICAL.inline_code_size_pt,
) -> str:
    """Convert common inline Markdown to safe ReportLab paragraph markup."""
    chunks: list[str] = []
    previous = 0
    for match in INLINE_MARKUP.finditer(source):
        chunks.append(escape(source[previous : match.start()]))
        value = match.group()
        if value.startswith("`"):
            chunks.append(
                f'<font name="{BOTANICAL.code_font}" size="{code_size_pt:.1f}" '
                f'color="{BOTANICAL.inline_code_color}">'
                f"{escape(value[1:-1])}</font>"
            )
        elif value.startswith("**"):
            chunks.append(f"<b>{escape(value[2:-2])}</b>")
        elif value.startswith(("*", "_")):
            chunks.append(f"<i>{escape(value[1:-1])}</i>")
        elif value.startswith("$"):
            if math_image is not None:
                chunks.append(math_image(value[1:-1]))
            else:
                chunks.append(
                    f'<font name="Botanical Serif-Italic" '
                    f'color="{BOTANICAL.forest}">'
                    f"{escape(value[1:-1])}</font>"
                )
        else:
            label, _, target = value[1:-1].partition("](")
            chunks.append(
                f'<u>{escape(label)}</u> <font color="{BOTANICAL.muted}">({escape(target)})</font>'
            )
        previous = match.end()
    chunks.append(escape(source[previous:]))
    return "".join(chunks).replace("\n", "<br/>")
