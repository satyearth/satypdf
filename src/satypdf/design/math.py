"""Local MathText-to-PNG rendering for saved mathematical expressions."""

from functools import lru_cache
from io import BytesIO

from satypdf.design.tokens import BOTANICAL
from satypdf.design.typography import font_files
from satypdf.errors import UnsupportedMathError

MATH_RENDER_DPI = 240


def math_expression(expression: str) -> str:
    formula = expression.strip()
    for start, end in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
        if formula.startswith(start) and formula.endswith(end):
            return formula[len(start):-len(end)].strip()
    return formula


@lru_cache(maxsize=256)
def render_math_png(expression: str, size_pt: float = 13.0) -> bytes:
    """Typeset a Matplotlib MathText expression without invoking a TeX process."""
    from matplotlib import rc_context
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import math_to_image

    formula = math_expression(expression)
    if not formula:
        raise UnsupportedMathError("A saved mathematical expression is empty.")

    output = BytesIO()
    try:
        with rc_context(
            {
                "figure.facecolor": BOTANICAL.ivory,
                "savefig.facecolor": BOTANICAL.ivory,
                "savefig.transparent": False,
                "text.usetex": False,
                "mathtext.fontset": "dejavusans",
            }
        ):
            math_to_image(
                f"${formula}$",
                output,
                dpi=MATH_RENDER_DPI,
                format="png",
                prop=FontProperties(fname=str(font_files().serif_regular), size=size_pt),
                color=BOTANICAL.forest,
            )
    except (ValueError, RuntimeError) as exc:
        raise UnsupportedMathError(
            f"Cannot typeset saved mathematical expression {formula!r}: {exc}"
        ) from exc
    return output.getvalue()
