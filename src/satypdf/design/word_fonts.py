"""Word font embedding for the bundled, editable Botanical faces."""

from uuid import uuid4

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.oxml import serialize_part_xml
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

from satypdf.design.tokens import BOTANICAL
from satypdf.design.typography import font_files

OBFUSCATED_FONT = "application/vnd.openxmlformats-officedocument.obfuscatedFont"


def embed_docx_fonts(document: object) -> None:
    files = font_files()
    families = (
        (
            BOTANICAL.heading_font,
            "Georgia",
            "roman",
            (files.serif_regular, files.serif_bold, files.serif_italic, files.serif_bold_italic),
        ),
        (
            BOTANICAL.body_font,
            "Arial",
            "swiss",
            (files.sans_regular, files.sans_bold, files.sans_italic),
        ),
        (
            BOTANICAL.code_font,
            "Courier New",
            "modern",
            (files.mono_regular, files.mono_bold),
        ),
    )
    font_table = document.part.part_related_by(RT.FONT_TABLE)
    root = parse_xml(font_table.blob)
    for family, fallback, classification, faces in families:
        font = OxmlElement("w:font")
        font.set(qn("w:name"), family)
        for tag, value in (
            ("altName", fallback),
            ("family", classification),
            ("pitch", "fixed" if classification == "modern" else "variable"),
        ):
            element = OxmlElement(f"w:{tag}")
            element.set(qn("w:val"), value)
            font.append(element)
        for variant, face in zip(("Regular", "Bold", "Italic", "BoldItalic"), faces):
            key = uuid4()
            data = bytearray(face.read_bytes())
            mask = key.bytes[::-1] * 2
            for index, value in enumerate(mask):
                data[index] ^= value
            part = Part(
                PackURI(f"/word/fonts/{face.stem}.odttf"),
                OBFUSCATED_FONT,
                bytes(data),
                font_table.package,
            )
            embedded = OxmlElement(f"w:embed{variant}")
            embedded.set(qn("r:id"), font_table.relate_to(part, RT.FONT))
            embedded.set(qn("w:fontKey"), "{" + str(key).upper() + "}")
            font.append(embedded)
        root.append(font)
    font_table._blob = serialize_part_xml(root)
