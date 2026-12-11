"""Present an export result through the notebook's normal display hook."""

from html import escape
from pathlib import Path
from urllib.parse import quote

from satypdf.hosted import COLAB, KAGGLE


class ExportedPath(type(Path())):
    """A filesystem path with a rich display for a completed export."""

    def _repr_mimebundle_(self, include=None, exclude=None):
        info = getattr(self, "_export_info", None)
        if info is None:
            return {}
        absolute, link_from, platform = info
        hint = {
            COLAB: "Download it from the Colab Files pane.",
            KAGGLE: "Download it from the Kaggle Output file pane.",
        }.get(platform, "")
        label = escape(self.name)
        if link_from is not None and absolute.is_relative_to(link_from):
            href = quote(absolute.relative_to(link_from).as_posix())
            label = f'<a href="./{href}" target="_blank" rel="noopener noreferrer">{label}</a>'
        plain = f"Exported {self.name}\n{absolute}"
        html = f"<div><strong>Exported</strong> {label}<br><code>{escape(str(absolute))}</code>"
        if hint:
            plain += "\n" + hint
            html += f"<br>{hint}"
        return {
            mime: value
            for mime, value in {"text/plain": plain, "text/html": html + "</div>"}.items()
            if (include is None or mime in include) and (exclude is None or mime not in exclude)
        }


def notebook_result(
    path: Path, absolute: Path, platform: str | None, link_from: Path | None,
) -> Path:
    if platform is None:
        return path
    result = ExportedPath(path)
    jupyter_folder = link_from if platform == "Jupyter" else None
    result._export_info = absolute, jupyter_folder, platform
    return result
