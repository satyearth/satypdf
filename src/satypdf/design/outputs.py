"""Validation and classification of saved notebook output MIME bundles."""

from dataclasses import dataclass
from typing import Any

from satypdf.errors import UnsupportedOutputError


@dataclass(frozen=True)
class OutputBlock:
    kind: str
    content: Any
    label: str


def classify_output(output: dict[str, Any]) -> OutputBlock:
    """Select one usable stored representation or report the unsupported MIME."""
    output_type = output.get("output_type")
    if output_type == "stream":
        name = str(output.get("name", "stdout"))
        return OutputBlock("warning" if name == "stderr" else "text", output.get("text", ""), name)
    if output_type == "error":
        value = output.get("evalue", "")
        label = str(output.get("ename", "Error")) + (f": {value}" if value else "")
        traceback = "\n".join(output.get("traceback", ()))
        return OutputBlock("error", traceback or label, label)
    if output_type not in {"display_data", "execute_result"}:
        raise UnsupportedOutputError(
            f"Unsupported saved notebook output type: {output_type!r}."
        )

    data = output.get("data", {})
    if not isinstance(data, dict):
        raise UnsupportedOutputError("Saved notebook output MIME bundle is invalid.")

    for mime, kind in (
        ("image/png", "image"),
        ("image/jpeg", "image"),
        ("image/gif", "image"),
        ("image/webp", "image"),
        ("image/bmp", "image"),
        ("image/tiff", "image"),
        ("image/svg+xml", "image"),
        ("text/html", "html"),
        ("text/markdown", "markdown"),
        ("text/latex", "math"),
        ("application/json", "json"),
    ):
        if mime in data:
            return OutputBlock(kind, data[mime], mime)

    available = ", ".join(sorted(data)) or "no MIME representations"
    if "text/plain" in data and not any(
        mime.startswith(("application/vnd.plotly", "application/vnd.vega",
                         "application/vnd.bokeh", "application/vnd.jupyter.widget"))
        for mime in data
    ):
        return OutputBlock("text", data["text/plain"], "text/plain")
    raise UnsupportedOutputError(
        f"Cannot render saved notebook output ({available}). Save a static image, "
        "table, or supported text representation in the notebook."
    )
