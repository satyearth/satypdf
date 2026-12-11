"""Rasterize self-contained saved SVG charts without loading external resources."""

import base64
import binascii
import re
from io import BytesIO
from xml.etree.ElementTree import ParseError, tostring

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from PIL import Image
from resvg_py import svg_to_bytes

from satypdf.design.typography import font_files
from satypdf.errors import UnsupportedOutputError

SVG_NS = "{http://www.w3.org/2000/svg}"
STANDARD_DTD = re.compile(
    r'<!DOCTYPE svg PUBLIC\s+"-//W3C//DTD SVG 1\.1//EN"\s+'
    r'"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>'
)
LOCAL_REFERENCE = re.compile(r"#[^\s#'\x22()<>]+")
CSS_REFERENCE = re.compile(r"url\(\s*(['\x22]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
RASTER_REFERENCE = re.compile(
    r"data:image/(?:png|jpeg|gif|webp);base64,[a-zA-Z0-9+/=\s]+"
)
MAX_SVG_CHARS = 24 * 1024 * 1024
UNSUPPORTED_ELEMENTS = {
    "script", "foreignObject", "animate", "animateColor", "animateMotion",
    "animateTransform", "set", "discard", "switch",
}


def render_svg_png(source: str) -> bytes:
    """Validate references and render at a bounded size proportional to the chart."""
    if len(source) > MAX_SVG_CHARS:
        raise UnsupportedOutputError("Saved SVG exceeds the supported source size.")
    try:
        root = fromstring(STANDARD_DTD.sub("", source), forbid_dtd=True)
    except (ParseError, DefusedXmlException) as exc:
        raise UnsupportedOutputError("Saved SVG is invalid or contains unsafe XML.") from exc
    if root.tag != f"{SVG_NS}svg":
        raise UnsupportedOutputError("Saved SVG has no SVG root element.")

    for metadata in root.findall(f"{SVG_NS}metadata"):
        root.remove(metadata)
    for element in root.iter():
        if not element.tag.startswith(SVG_NS):
            raise UnsupportedOutputError("Saved SVG contains foreign elements.")
        tag = element.tag.removeprefix(SVG_NS)
        if tag in UNSUPPORTED_ELEMENTS:
            raise UnsupportedOutputError(f"Saved SVG contains unsupported {tag!r} content.")
        for key, value in element.attrib.items():
            attr = key.split("}")[-1].lower()
            if attr.startswith("on") or attr in {"base", "src"}:
                raise UnsupportedOutputError("Saved SVG contains executable or external content.")
            if attr == "href" and not LOCAL_REFERENCE.fullmatch(value):
                if tag != "image" or not RASTER_REFERENCE.fullmatch(value):
                    raise UnsupportedOutputError(
                        "Saved SVG refers to an external or unsupported resource."
                    )
                _validate_embedded_image(value)
            _validate_css(value)
        if tag == "style":
            _validate_css(element.text or "")

    shape = _svg_aspect(root.attrib)
    sizing = {"width" if shape >= 1 else "height": 2000}
    fonts = font_files()
    try:
        return svg_to_bytes(
            svg_string=tostring(root, encoding="unicode"),
            skip_system_fonts=True,
            dpi=96,
            font_files=[
                str(fonts.sans_regular), str(fonts.sans_bold), str(fonts.serif_regular),
                str(fonts.mono_regular),
            ],
            font_family="Botanical Sans",
            sans_serif_family="Botanical Sans",
            serif_family="Botanical Serif",
            monospace_family="Botanical Mono",
            **sizing,
        )
    except (ValueError, OverflowError) as exc:
        raise UnsupportedOutputError(f"Could not rasterize saved SVG: {exc}") from exc


def _validate_css(css: str) -> None:
    # Do not pass CSS escapes, imports, or non-fragment URL values to the renderer.
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    if "\\" in css or "@import" in css.lower() or any(
        not LOCAL_REFERENCE.fullmatch(match[2]) for match in CSS_REFERENCE.finditer(css)
    ):
        raise UnsupportedOutputError("Saved SVG CSS refers to an unsupported resource.")


def _validate_embedded_image(data_uri: str) -> None:
    try:
        data = base64.b64decode("".join(data_uri.partition(",")[2].split()), validate=True)
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "GIF", "WEBP"]) as image:
            if image.width * image.height > 40_000_000 or getattr(image, "n_frames", 1) > 1:
                raise UnsupportedOutputError("Saved SVG contains an oversized or animated image.")
            image.verify()
    except (binascii.Error, OSError, Image.DecompressionBombError) as exc:
        raise UnsupportedOutputError("Saved SVG contains an unreadable embedded image.") from exc


def _svg_aspect(attributes: dict[str, str]) -> float:
    def size(key: str) -> float:
        value = re.fullmatch(r"([0-9.]+)(px|pt|pc|mm|cm|in)?", attributes.get(key, ""))
        if not value:
            return 0
        units = {None: 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4,
                 "cm": 96 / 2.54, "in": 96}
        return float(value[1]) * units[value[2]]

    try:
        width, height = size("width"), size("height")
        if not width or not height:
            _, _, width, height = map(
                float, re.split(r"[ ,]+", attributes.get("viewBox", "").strip())
            )
        ratio = width / height
    except (ValueError, ZeroDivisionError) as exc:
        raise UnsupportedOutputError("Saved SVG has no usable viewport.") from exc
    if not 0.001 <= ratio <= 1000:
        raise UnsupportedOutputError("Saved SVG has an unsupported viewport aspect ratio.")
    return ratio
