"""Searchable PDF paragraph text with licensed glyph fallbacks."""

from copy import copy
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from matplotlib import get_data_path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph

from satypdf.design.presentation import renderable_text
from satypdf.design.tokens import BOTANICAL
from satypdf.errors import UnsupportedOutputError


@lru_cache(maxsize=5120)
def _font_for(font: str, character: str) -> str:
    if character in "\n\r\t" or ord(character) in pdfmetrics.getFont(font).face.charWidths:
        return font
    mono = font.startswith(BOTANICAL.code_font)
    families = ("DejaVuSansMono", "DejaVuSans") if mono else ("DejaVuSans",)
    for family in families:
        if family not in pdfmetrics.getRegisteredFontNames():
            file = Path(get_data_path()) / "fonts" / "ttf" / f"{family}.ttf"
            pdfmetrics.registerFont(TTFont(family, str(file)))
        if ord(character) in pdfmetrics.getFont(family).face.charWidths:
            return family
    raise UnsupportedOutputError(f"No bundled PDF font covers U+{ord(character):04X} ({character!r}).")


class SearchableParagraph(Paragraph):
    """Apply fallback faces to parsed text, independently of styles and markup."""

    def __init__(self, text: str | None, style=None, bulletText=None, frags=None, **kw):
        if text is not None:
            renderable_text(text)
        super().__init__(text, style, bulletText, frags, **kw)
        if frags is None:
            parsed = []
            for frag in self.frags:
                if not getattr(frag, "text", ""):
                    parsed.append(frag)
                    continue
                for font, characters in groupby(frag.text, key=lambda c: _font_for(frag.fontName, c)):
                    part = copy(frag)
                    part.fontName = font
                    part.text = "".join(characters)
                    parsed.append(part)
            self.frags = parsed
