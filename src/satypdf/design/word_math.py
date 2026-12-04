"""Word-native equations for a conservative subset of saved TeX."""

from xml.etree.ElementTree import Element, ParseError, fromstring

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from latex2mathml import exceptions as latex_errors
from latex2mathml.converter import convert

from satypdf.design.math import math_expression
from satypdf.design.tokens import BOTANICAL

STRUCTURES = {
    "mfrac": ("f", ("num", "den")),
    "msub": ("sSub", ("e", "sub")),
    "msup": ("sSup", ("e", "sup")),
    "msubsup": ("sSubSup", ("e", "sub", "sup")),
}
OPERATORS_WITH_LIMITS = "∑∏∫∮⋃⋂"
CONVERSION_ERRORS = (
    ParseError, ValueError, KeyError, IndexError, RecursionError,
    latex_errors.NumeratorNotFoundError, latex_errors.DenominatorNotFoundError,
    latex_errors.ExtraLeftOrMissingRightError, latex_errors.MissingSuperScriptOrSubscriptError,
    latex_errors.DoubleSubscriptsError, latex_errors.DoubleSuperscriptsError,
    latex_errors.NoAvailableTokensError, latex_errors.InvalidStyleForGenfracError,
    latex_errors.MissingEndError, latex_errors.InvalidAlignmentError,
    latex_errors.InvalidWidthError, latex_errors.LimitsMustFollowMathOperatorError,
)


def native_equation(expression: str, size: float) -> object | None:
    """Return editable OMML if every feature can be represented faithfully."""
    formula = math_expression(expression)
    if not formula or len(formula) > 120:
        return None
    try:
        tree = fromstring(convert(formula))
    except CONVERSION_ERRORS:
        # The converter raises distinct exceptions for malformed TeX tokens.
        # The existing MathText path remains responsible for the final diagnostic.
        return None
    equation = OxmlElement("m:oMath")
    try:
        _append_math(equation, tree, size)
    except ValueError:
        return None
    return equation if len(equation) else None


def _append_math(parent: object, node: Element, size: float) -> None:
    tag = node.tag.split("}")[-1]
    if tag in {"math", "mrow"}:
        for child in node:
            _append_math(parent, child, size)
        return
    if tag in {"mi", "mn", "mo", "mtext"}:
        value = node.text or ""
        if not value or "\\" in value or node.get("stretchy") == "true":
            raise ValueError("Unsupported MathML token")
        run = OxmlElement("m:r")
        if tag == "mtext":
            math_properties = OxmlElement("m:rPr")
            math_properties.append(OxmlElement("m:nor"))
            run.append(math_properties)
        properties = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), BOTANICAL.forest.lstrip("#"))
        properties.append(color)
        font_size = OxmlElement("w:sz")
        font_size.set(qn("w:val"), str(round(size * 2)))
        properties.append(font_size)
        run.append(properties)
        text = OxmlElement("m:t")
        text.text = value
        run.append(text)
        parent.append(run)
        return
    if tag in STRUCTURES:
        name, arguments = STRUCTURES[tag]
        if len(arguments) != len(node):
            raise ValueError("Invalid MathML structure")
        if tag.startswith("ms") and any(
            symbol in OPERATORS_WITH_LIMITS for symbol in "".join(node[0].itertext())
        ):
            raise ValueError("Operator with limits")
        structure = OxmlElement(f"m:{name}")
        for argument, child in zip(arguments, node, strict=True):
            slot = OxmlElement(f"m:{argument}")
            scale = 0.8 if tag == "mfrac" else 0.72 if argument in {"sub", "sup"} else 1
            _append_math(slot, child, size * scale)
            structure.append(slot)
        parent.append(structure)
        return
    if tag in {"msqrt", "mroot"}:
        root = OxmlElement("m:rad")
        properties = OxmlElement("m:radPr")
        hide_degree = OxmlElement("m:degHide")
        hide_degree.set(qn("m:val"), "1" if tag == "msqrt" else "0")
        properties.append(hide_degree)
        root.append(properties)
        degree = OxmlElement("m:deg")
        content = OxmlElement("m:e")
        if tag == "mroot":
            if len(node) != 2:
                raise ValueError("Invalid indexed root")
            _append_math(degree, node[1], size * 0.72)
            _append_math(content, node[0], size)
        else:
            for child in node:
                _append_math(content, child, size)
        root.append(degree)
        root.append(content)
        parent.append(root)
        return
    raise ValueError(f"Unsupported native equation structure {tag}")
