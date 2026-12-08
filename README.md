# SatyPDF

**Local-first Python notebook export to publication-quality PDF and editable DOCX.**

[![PyPI](https://img.shields.io/pypi/v/satypdf?color=193E32)](https://pypi.org/project/satypdf/)
[![GitHub release](https://img.shields.io/badge/release-v0.2.1-193E32)](https://github.com/satyearth/satypdf/releases/tag/v0.2.1)
[![Python >=3.11](https://img.shields.io/badge/python-%3E%3D3.11-193E32)](https://github.com/satyearth/satypdf/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-B56B4D)](https://github.com/satyearth/satypdf/blob/main/LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/satyearth/satypdf/blob/main/satypdf.ipynb)

SatyPDF turns saved `.ipynb` notebooks into clean, publication-grade **PDF** and editable Microsoft Word (`.docx`) documents without re-executing notebook code or adding promotional branding. Saved cell order is preserved, and each saved output remains immediately beneath its code cell.

<table>
  <tr>
    <th>PDF Output (<a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.pdf">botanical-showcase.pdf</a>)</th>
    <th>Editable DOCX Output (<a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.docx">botanical-showcase.docx</a>)</th>
  </tr>
  <tr>
    <td align="center">
      <a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.pdf">
        <img src="https://raw.githubusercontent.com/satyearth/satypdf/main/examples/botanical-showcase.pdf-preview.png" alt="SatyPDF Botanical V2 PDF first-page preview" width="380" />
      </a>
    </td>
    <td align="center">
      <a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.docx">
        <img src="https://raw.githubusercontent.com/satyearth/satypdf/main/examples/botanical-showcase.docx-preview.png" alt="SatyPDF Botanical V2 DOCX first-page preview" width="380" />
      </a>
    </td>
  </tr>
</table>

*Pre-rendered from [botanical-showcase.ipynb](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.ipynb). The DOCX preview reflects local OOXML and headless Edge rendering; interactive Microsoft Word pagination verification for the updated layout remains pending.*

---

## Features

- **Permanent Botanical V2 design:** Ivory paper (`#FCFAF5`), forest (`#193E32`), sage (`#EDEFE7`), and terracotta (`#B56B4D`) tokens paired with bundled SIL OFL Lora, Source Sans 3, and Source Code Pro fonts.
- **Zero re-execution:** Reads saved notebook files only and preserves all saved outputs (`stdout`/`stderr`, HTML and Markdown tables, PNG/JPEG/SVG charts, JSON, warnings, tracebacks, and TeX math) in original cell order.
- **Publication typography & tables:** Proportional content-weighted column widths, column-aligned numeric headers, Markdown column alignments (`:---`, `:---:`, `---:`), nested bullet and ordered lists, and repeated headers across page breaks.
- **Intelligent pagination:** Keeps compact code cells with their outputs, splits long code blocks and multi-page tracebacks smoothly, and bands wide tables while repeating the first column for row context.
- **Searchable PDF & native editable DOCX:** Selectable PDF text alongside editable Word headings, code, tables, and Office Math (`m:oMath` for supported expressions with local MathText fallback).
- **Local-only & unbranded:** Centered page numbers only; no watermarks, telemetry, external APIs, or implicit network requests.

---

## Installation

SatyPDF requires **Python 3.11 or later** and is available on PyPI starting with **`v0.2.1`**. Install inside a **clean isolated environment**:

```shell
python -m venv .venv
# Activate the virtual environment, then:
pip install satypdf
```

In Google Colab, install inside a notebook cell with:

```python
%pip install satypdf
```

> **Isolated environments & Streamlit/Pillow dependency conflicts:** SatyPDF enforces `Pillow>=13.0.0,<14` to exclude Pillow `<=12.3.0` ([GHSA-78g4-xqwv-q3g8](https://github.com/python-pillow/Pillow/security/advisories/GHSA-78g4-xqwv-q3g8)). Shared or Anaconda `base` environments containing packages with older Pillow caps — such as `streamlit` `1.40.0`–`1.50.0`, which pin `pillow<12,>=7.1.0` (`streamlit 1.68.0` updates this to `pillow<14,>=9.2.0`) — will fail dependency resolution or risk breaking existing packages if Pillow is upgraded in place. Always use a separate virtual environment (`python -m venv ...`) or a dedicated conda environment (`conda create -n satypdf python=3.12 -y`), and leave Anaconda `base` unmodified.

### Release archives & source installation

Verified release wheels and source archives are also distributed via [GitHub Releases (`v0.2.1`)](https://github.com/satyearth/satypdf/releases/tag/v0.2.1):

```shell
# Install directly from the v0.2.1 Git tag
pip install "git+https://github.com/satyearth/satypdf.git@v0.2.1"

# Or install a downloaded release wheel
pip install satypdf-0.2.1-py3-none-any.whl

# Or install from a local checkout / unpacked source distribution
pip install .
```

---

## Quick start

Save your `.ipynb` notebook with its outputs, add this cell, and run it to write a sibling `.pdf` using the notebook's filename stem:

```python
import satypdf

satypdf.export()
```

`satypdf.export()` returns a `pathlib.Path` pointing to the generated document. Calls without a custom filename (`()`, `"pdf"`, `"docs"`) write next to the saved notebook; custom destinations write to the given path (relative to the current working directory if not absolute).

---

## Export API (All Six Variants)

`satypdf.export` takes at most one positional argument, preserves the source notebook byte-for-byte, and refuses to overwrite any existing destination file (raising `ExportDestinationError`). Standalone `satypdf.export(...)` cells and cells tagged `satypdf-export` are automatically omitted from exports.

```python
import satypdf

satypdf.export()
satypdf.export("pdf")
satypdf.export("docs")
satypdf.export("analysis.pdf")
satypdf.export("analysis.docs")
satypdf.export("analysis.docx")
```

Run **one call per target destination** to avoid filename collisions:

1. **`satypdf.export()`** — Exports a **PDF** next to the active saved notebook using its stem (`<notebook_stem>.pdf`).
2. **`satypdf.export("pdf")`** — Explicitly selects **PDF** using `<notebook_stem>.pdf`. Calling this after `satypdf.export()` on the same notebook raises `ExportDestinationError` unless the first file is moved or removed.
3. **`satypdf.export("docs")`** — Selects editable **DOCX** next to the active saved notebook using `<notebook_stem>.docx`.
4. **`satypdf.export("analysis.pdf")`** — Exports a **PDF** to `analysis.pdf` in the current working directory (or to an explicit local path if given).
5. **`satypdf.export("analysis.docs")`** — Selects **DOCX** and normalizes the `.docs` extension to `analysis.docx`.
6. **`satypdf.export("analysis.docx")`** — Exports an editable **DOCX** to `analysis.docx`. Because variant 5 also normalizes to `analysis.docx`, running both in the same directory requires moving or using separate directories/filenames.

---

## Saved-Notebook Workflow & Google Colab Tutorial

Because notebook kernels do not have a portable API to read unsaved frontend cell contents, SatyPDF always reads a **saved `.ipynb` snapshot**:

- **Jupyter Notebook / JupyterLab / VS Code Jupyter:** Save the notebook with its outputs before calling `satypdf.export(...)`.
- **Hosted notebooks & explicit paths:** Set `SATYPDF_NOTEBOOK_PATH` to the path of a saved `.ipynb` file (for example, a downloaded or uploaded `.ipynb` copy).
- **Standalone Python scripts:** If a directory contains a single `.ipynb` file, `satypdf.export(...)` discovers it automatically.

Open the interactive [Google Colab Tutorial (`satypdf.ipynb`)](https://github.com/satyearth/satypdf/blob/main/satypdf.ipynb) via [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/satyearth/satypdf/blob/main/satypdf.ipynb) to walk through `%pip install satypdf`, sample DataFrame/chart/equation exports, collision-free demonstrations of all six API variants, and `google.colab.files.download()`.

---

## Example Documents

Synthetic saved notebooks and their exported PDF and DOCX showcases are located in [`examples/`](https://github.com/satyearth/satypdf/tree/main/examples) (and packaged inside the `.tar.gz` source distribution):

| Example | Saved notebook | PDF | Editable DOCX |
| --- | --- | --- | --- |
| Botanical field journal | [botanical-showcase.ipynb](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.pdf) | [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.docx) |
| Referral turnaround analytics | [data-analytics-showcase.ipynb](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.pdf) | [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.docx) |
| Building energy model | [machine-learning-showcase.ipynb](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.pdf) | [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.docx) |

These fixtures include prefilled saved outputs; export them directly without executing the excerpt cells. Release wheels and source archives are published on [GitHub Releases](https://github.com/satyearth/satypdf/releases) (see [CHANGELOG.md](https://github.com/satyearth/satypdf/blob/main/CHANGELOG.md)).

---

## Troubleshooting

| Error | Cause | Resolution |
| --- | --- | --- |
| `NotebookNotFoundError` | No single saved `.ipynb` could be identified automatically (e.g. hosted Colab/Kaggle or non-local URI). | Save a `.ipynb` copy locally and set `SATYPDF_NOTEBOOK_PATH` to its path. |
| `NotebookUnsavedError` | Kernel execution history conflicts with the saved file on disk. | Save the notebook (`Ctrl+S`) with updated outputs before exporting. |
| `NotebookAmbiguousError` | Multiple `.ipynb` files exist in the directory outside a matched kernel session. | Run inside a matched notebook kernel or set `SATYPDF_NOTEBOOK_PATH`. |
| `ExportDestinationError` | Destination file already exists or path cannot be resolved safely. | Delete/rename the existing output file or pass a new custom filename. |
| `UnsupportedFormatError` | Unsupported format keyword, file extension, or non-local path (network share/device name). | Pass `()`, `"pdf"`, `"docs"`, or a local filename ending in `.pdf`, `.docs`, or `.docx`. |
| `UnsupportedOutputError` | Saved output is interactive-only (Plotly/Bokeh/Vega/widget without static MIME), malformed HTML/SVG, or unsupported control chars. | Save a static PNG/JPEG/SVG or plain HTML table output in the notebook. |
| `UnsupportedMathError` | Saved TeX uses commands outside Matplotlib MathText's supported subset. | Simplify or rewrite the expression using standard MathText-compatible TeX. |

---

## Compatibility, Privacy & Limitations

- **Verified environments:** Windows x64 (`Python 3.11`, `3.12`, `3.13`, and `3.14`) with clean wheel installs, full test passes, and Windows Jupyter Notebook 7, JupyterLab 4, and VS Code Jupyter local-kernel exports ([Compatibility Matrix](https://github.com/satyearth/satypdf/blob/main/docs/COMPATIBILITY.md)).
- **Unverified platforms:** Linux, macOS, hosted Google Colab, and hosted Kaggle remain unverified end-to-end. Interactive Microsoft Word pagination verification for the updated DOCX layout remains pending (OOXML structure checks and headless Edge renders passed after headless Word COM timed out).
- **Privacy & security:** Export executes neither notebook code nor HTML scripts, validates SVGs via `defusedxml` without external resources, enforces MIME-strict Pillow raster decoding, and performs zero network calls ([Security Review](https://github.com/satyearth/satypdf/blob/main/docs/SECURITY.md), [Architecture Blueprint](https://github.com/satyearth/satypdf/blob/main/docs/BLUEPRINT.md), [Progress Record](https://github.com/satyearth/satypdf/blob/main/docs/PROGRESS.md)).

---

## License

SatyPDF is licensed under the [MIT License](https://github.com/satyearth/satypdf/blob/main/LICENSE). Bundled fonts (Lora, Source Sans 3, Source Code Pro) are licensed under the [SIL Open Font License](https://github.com/satyearth/satypdf/blob/main/src/satypdf/fonts/ATTRIBUTION.txt).
