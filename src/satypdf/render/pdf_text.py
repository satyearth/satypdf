"""Searchable PDF paragraph text with licensed glyph fallbacks."""

import os
import re
import sys
import unicodedata
from copy import copy
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from threading import RLock

from matplotlib import get_data_path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.platypus import Paragraph

from satypdf.design.presentation import renderable_text
from satypdf.design.tokens import BOTANICAL
from satypdf.errors import UnsupportedOutputError

_CMap_NON_BMP = re.compile(r"(?m)(^<[0-9A-F]{2}> <)([0-9A-F]{5,6})(>$)")
_FONT_LOCK = RLock()


class UnicodeTrueTypeFont(TTFont):
    def addObjects(self, document):
        """Encode supplementary characters as UTF-16BE in this PDF's CMaps."""
        super().addObjects(document)
        internal = document.fontMapping[self.fontName].lstrip("/") + "+"
        for name, font in document.idToObject["BasicFonts"].dict.items():
            if name.startswith(internal):
                mapping = document.idToObject[font.ToUnicode.name]
                mapping.content = _CMap_NON_BMP.sub(_utf16_mapping, mapping.content)


def _utf16_mapping(match: re.Match) -> str:
    encoded = chr(int(match[2], 16)).encode("utf-16-be").hex().upper()
    return f"{match[1]}{encoded}{match[3]}"


@lru_cache(maxsize=32)
def _load_fallback(path: Path) -> str | None:
    name = f"SatyPDF-{path.stem}"
    with _FONT_LOCK:
        if name in pdfmetrics.getRegisteredFontNames():
            return name
        try:
            if not path.is_file():
                return None
            font = UnicodeTrueTypeFont(name, str(path))
            flags = int.from_bytes(font.face.get_table("OS/2")[8:10], "big")
            if flags & 0x0302:
                return None
        except (OSError, TTFError, KeyError):
            return None
        pdfmetrics.registerFont(font)
    return name


def _local_fallbacks(codepoint: int) -> tuple[Path, ...]:
    # Use known platform faces only. Never scan fonts, install them, or resolve URLs.
    if os.name == "nt":
        root = Path(os.environ.get("SystemRoot", "C:/Windows"))
        if not root.drive or root.drive.startswith("\\\\") or not root.is_absolute():
            return ()
        names = (
            ("seguiemj.ttf",) if codepoint >= 0x1F000
            else ("malgun.ttf", "msyh.ttc") if 0xAC00 <= codepoint <= 0xD7FF
            else ("YuGothR.ttc", "msgothic.ttc", "msyh.ttc") if 0x3040 <= codepoint <= 0x30FF
            else ("msyh.ttc", "simsun.ttc", "malgun.ttf")
        )
        return tuple(root / "Fonts" / name for name in names)
    if sys.platform.startswith("linux"):
        return (Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),)
    if sys.platform == "darwin":
        return (Path("/Library/Fonts/Arial Unicode.ttf"),)
    return ()


@lru_cache(maxsize=5120)
def _font_for(font: str, character: str) -> str:
    if unicodedata.bidirectional(character) in {"R", "AL", "RLE", "RLO", "RLI"} or (
        character == "\u200d" or 0x0900 <= ord(character) <= 0x0DFF
    ):
        raise UnsupportedOutputError(
            "This PDF text needs script shaping or bidirectional layout. Use DOCX for this text."
        )
    if character in "\n\r\t" or ord(character) in pdfmetrics.getFont(font).face.charWidths:
        return font
    mono = font.startswith(BOTANICAL.code_font)
    families = ("DejaVuSansMono", "DejaVuSans") if mono else ("DejaVuSans",)
    bundled = tuple(
        Path(get_data_path()) / "fonts" / "ttf" / f"{family}.ttf" for family in families
    )
    for path in (*bundled, *_local_fallbacks(ord(character))):
        family = _load_fallback(path)
        if family and ord(character) in pdfmetrics.getFont(family).face.charWidths:
            return family
    raise UnsupportedOutputError(
        f"No available PDF font covers U+{ord(character):04X} ({character!r}). "
        "Use DOCX for text that needs other fonts or script shaping."
    )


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
