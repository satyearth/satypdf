"""Licensed typography shared by both document formats."""

from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


@dataclass(frozen=True)
class FontFiles:
    serif_regular: Path
    serif_bold: Path
    serif_italic: Path
    serif_bold_italic: Path
    sans_regular: Path
    sans_semibold: Path
    sans_bold: Path
    sans_italic: Path
    mono_regular: Path
    mono_bold: Path


def font_files() -> FontFiles:
    root = files("satypdf").joinpath("fonts")
    return FontFiles(
        serif_regular=Path(str(root.joinpath("Serif-Regular.ttf"))),
        serif_bold=Path(str(root.joinpath("Serif-Bold.ttf"))),
        serif_italic=Path(str(root.joinpath("Serif-RegularItalic.ttf"))),
        serif_bold_italic=Path(str(root.joinpath("Serif-BoldItalic.ttf"))),
        sans_regular=Path(str(root.joinpath("Sans-Regular.ttf"))),
        sans_semibold=Path(str(root.joinpath("Sans-Semibold.ttf"))),
        sans_bold=Path(str(root.joinpath("Sans-Bold.ttf"))),
        sans_italic=Path(str(root.joinpath("Sans-RegularItalic.ttf"))),
        mono_regular=Path(str(root.joinpath("Mono-Regular.ttf"))),
        mono_bold=Path(str(root.joinpath("Mono-Bold.ttf"))),
    )


@lru_cache(maxsize=1)
def register_pdf_fonts() -> None:
    fonts = font_files()
    registered = {
        "Botanical Serif": fonts.serif_regular,
        "Botanical Serif-Bold": fonts.serif_bold,
        "Botanical Serif-Italic": fonts.serif_italic,
        "Botanical Serif-BoldItalic": fonts.serif_bold_italic,
        "Botanical Sans": fonts.sans_regular,
        "Botanical Sans-Semibold": fonts.sans_semibold,
        "Botanical Sans-Bold": fonts.sans_bold,
        "Botanical Sans-Italic": fonts.sans_italic,
        "Botanical Mono": fonts.mono_regular,
        "Botanical Mono-Bold": fonts.mono_bold,
    }
    for name, path in registered.items():
        if not path.is_file():
            raise FileNotFoundError(f"Bundled Botanical font is missing: {path}")
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(path)))
    pdfmetrics.registerFontFamily(
        "Botanical Serif",
        normal="Botanical Serif",
        bold="Botanical Serif-Bold",
        italic="Botanical Serif-Italic",
        boldItalic="Botanical Serif-BoldItalic",
    )
    pdfmetrics.registerFontFamily(
        "Botanical Sans",
        normal="Botanical Sans",
        bold="Botanical Sans-Bold",
        italic="Botanical Sans-Italic",
    )
    pdfmetrics.registerFontFamily(
        "Botanical Mono",
        normal="Botanical Mono",
        bold="Botanical Mono-Bold",
    )
