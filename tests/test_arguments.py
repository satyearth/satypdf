from pathlib import Path

import pytest

from satypdf.arguments import ExportFormat, parse_export_argument
from satypdf.errors import UnsupportedFormatError


@pytest.mark.parametrize(
    ("argument", "expected_format", "expected_name"),
    [
        (None, ExportFormat.PDF, "analysis.pdf"),
        ("pdf", ExportFormat.PDF, "analysis.pdf"),
        ("docs", ExportFormat.DOCX, "analysis.docx"),
        ("report.PDF", ExportFormat.PDF, "report.pdf"),
        ("report.docs", ExportFormat.DOCX, "report.docx"),
        ("report.docx", ExportFormat.DOCX, "report.docx"),
    ],
)
def test_export_argument_selects_format_and_destination(
    argument: str | None,
    expected_format: ExportFormat,
    expected_name: str,
) -> None:
    request = parse_export_argument(argument, Path("analysis.ipynb"))

    assert request.format is expected_format
    assert request.output_path.name == expected_name


@pytest.mark.parametrize("argument", ["docx", "report", "report.pptx", ""])
def test_invalid_destination_extension_is_rejected(argument: str) -> None:
    with pytest.raises(UnsupportedFormatError):
        parse_export_argument(argument, Path("analysis.ipynb"))


def test_format_only_destination_is_a_sibling_of_source() -> None:
    request = parse_export_argument("docs", Path("notebooks/analysis.ipynb"))

    assert request.output_path == Path("notebooks/analysis.docx")

