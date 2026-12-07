# SatyPDF

**Local-first Python notebook export to publication-quality PDF and editable DOCX.**

[![Version 0.2.0](https://img.shields.io/badge/version-0.2.0-193E32)](https://github.com/satyearth/satypdf/releases/tag/v0.2.0)
[![Python >=3.11](https://img.shields.io/badge/python-%3E%3D3.11-193E32)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-B56B4D)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/satyearth/satypdf/blob/main/satypdf.ipynb)

> **Availability notice:** This GitHub repository is **private** (opening the Colab link requires authorized repository permissions), and **PyPI publication is pending**. Install SatyPDF from the validated [v0.2.0 release wheel](https://github.com/satyearth/satypdf/releases/tag/v0.2.0) or a local source checkout.

SatyPDF converts saved `.ipynb` notebooks into clean PDF and editable Microsoft Word (`.docx`) documents without re-executing cells or adding promotional branding. Cell order and every saved output remain intact beneath their corresponding code cells.

<table>
  <tr>
    <th width="50%">PDF Output (<a href="examples/botanical-showcase.pdf">botanical-showcase.pdf</a>)</th>
    <th width="50%">Editable DOCX Output (<a href="examples/botanical-showcase.docx">botanical-showcase.docx</a>)</th>
  </tr>
  <tr>
    <td align="center">
      <a href="examples/botanical-showcase.pdf">
        <img src="examples/botanical-showcase.pdf-preview.png" alt="SatyPDF Botanical V2 PDF first-page preview" width="380" />
      </a>
    </td>
    <td align="center">
      <a href="examples/botanical-showcase.docx">
        <img src="examples/botanical-showcase.docx-preview.png" alt="SatyPDF Botanical V2 DOCX first-page preview" width="380" />
      </a>
    </td>
  </tr>
</table>

*Pre-rendered from [botanical-showcase.ipynb](examples/botanical-showcase.ipynb). The DOCX preview reflects local OOXML and headless Edge rendering; interactive Microsoft Word pagination verification for v0.2.0 is pending.*

---

## Features

- **Permanent Botanical V2 design:** Ivory paper (`#FCFAF5`), forest (`#193E32`), sage (`#EDEFE7`), and terracotta (`#B56B4D`) tokens paired with bundled SIL OFL Lora, Source Sans 3, and Source Code Pro typography.
- **Faithful saved-output preservation:** Retains saved cell order and renders `stdout`/`stderr`, HTML and Markdown tables, static PNG/JPEG/SVG charts, JSON, warnings, tracebacks, and TeX equations without running notebook code.
- **Structured tables & Markdown:** Proportional content-weighted column widths, column-aligned numeric headers, Markdown column alignments (`:---`, `:---:`, `---:`), nested bullet and ordered lists, and repeating headers across page breaks.
- **Intelligent pagination:** Keeps compact code cells with their outputs, splits long code blocks and tracebacks cleanly across pages, and wraps wide tables into banded column groups repeating the first column.
- **Dual-format fidelity:** Searchable, selectable PDF text alongside native editable Word headings, tables, code blocks, and supported Office Math (`m:oMath`) equations with local MathText fallback.
- **Zero branding & local-only execution:** Subtle centered page numbers only; no telemetry, watermarks, external APIs, or implicit network calls.

---

## Installation

SatyPDF `0.2.0` requires **Python 3.11 or later**. Because PyPI publication is pending and this repository is private, download the validated wheel (`satypdf-0.2.0-py3-none-any.whl`) or source archive from the [SatyPDF v0.2.0 Release](https://github.com/satyearth/satypdf/releases/tag/v0.2.0) and install locally:

```shell
# Install from the downloaded v0.2.0 release wheel
python -m pip install satypdf-0.2.0-py3-none-any.whl

# Or install from a local repository checkout / unpacked source archive
python -m pip install .
```

> Do not run `pip install satypdf` yet—PyPI package distribution is pending release approval.

---

## Quick start

Save your notebook with its outputs, add this cell, and run it to create a sibling `.pdf` using the notebook's filename stem:

```python
import satypdf

satypdf.export()
```

---

## Export API (All Six Variants)

Run one call per export. `satypdf.export` takes at most one positional argument and returns a `pathlib.Path`. Existing destination files are never overwritten (`ExportDestinationError` is raised). Standalone `satypdf.export(...)` cells and cells tagged `satypdf-export` are omitted from exported documents automatically.

```python
import satypdf

satypdf.export()
satypdf.export("pdf")
satypdf.export("docs")
satypdf.export("analysis.pdf")
satypdf.export("analysis.docs")
satypdf.export("analysis.docx")
```

| Call | Output format | Destination rule |
| --- | --- | --- |
| `satypdf.export()` | PDF | Sibling `<notebook_stem>.pdf` |
| `satypdf.export("pdf")` | PDF | Sibling `<notebook_stem>.pdf` (same target as `export()`) |
| `satypdf.export("docs")` | DOCX | Sibling `<notebook_stem>.docx` |
| `satypdf.export("analysis.pdf")` | PDF | Custom local path `analysis.pdf` |
| `satypdf.export("analysis.docs")` | DOCX | Custom local path normalized to `analysis.docx` |
| `satypdf.export("analysis.docx")` | DOCX | Custom local path `analysis.docx` |

---

## Google Colab Tutorial

See [satypdf.ipynb](satypdf.ipynb) (or launch via the **Open in Colab** badge above if you have access to this private repository) for a step-by-step walkthrough covering:

1. Uploading and installing `satypdf-0.2.0-py3-none-any.whl` in Colab (Python ≥ 3.11).
2. Exporting saved notebooks via `SATYPDF_NOTEBOOK_PATH` (required because Colab does not expose live unsaved frontend state to the kernel).
3. Collision-free demonstrations of all six `satypdf.export()` variants with sample Markdown, DataFrames, Matplotlib charts, and equations.
4. Downloading generated PDF and DOCX files with `google.colab.files.download()`.

---

## Example Documents

Downloadable synthetic fixtures and their v0.2.0 PDF and DOCX exports are included in [`examples/`](examples) and attached to the [SatyPDF v0.2.0 Release](https://github.com/satyearth/satypdf/releases/tag/v0.2.0):

| Example | Saved notebook | PDF | Editable DOCX |
| --- | --- | --- | --- |
| Botanical field journal | [botanical-showcase.ipynb](examples/botanical-showcase.ipynb) | [PDF](examples/botanical-showcase.pdf) | [DOCX](examples/botanical-showcase.docx) |
| Referral turnaround analytics | [data-analytics-showcase.ipynb](examples/data-analytics-showcase.ipynb) | [PDF](examples/data-analytics-showcase.pdf) | [DOCX](examples/data-analytics-showcase.docx) |
| Building energy model | [machine-learning-showcase.ipynb](examples/machine-learning-showcase.ipynb) | [PDF](examples/machine-learning-showcase.pdf) | [DOCX](examples/machine-learning-showcase.docx) |

These sample notebooks contain code excerpts with prefilled outputs; export them directly without re-running the excerpt cells. See [CHANGELOG.md](CHANGELOG.md) for release notes.

---

## Compatibility & Limitations

- **Verified environments:** Windows x64 (`Python 3.11.18`, `3.12.10`, `3.13.18`, and `3.14.10`) with clean wheel installs and full test coverage; real saved-file exports verified on Windows in Jupyter Notebook 7, JupyterLab 4, and VS Code Jupyter. Full details in [Compatibility Matrix](docs/COMPATIBILITY.md).
- **Unverified platforms:** Linux, macOS, hosted Google Colab, and hosted Kaggle remain unverified end-to-end. Interactive Microsoft Word pagination verification for v0.2.0 `.docx` renders remains pending (OOXML and headless Edge checks passed after headless Word COM timed out).
- **Saved-snapshot workflow:** Export reads saved `.ipynb` files only. Save after editing or running cells, or set `SATYPDF_NOTEBOOK_PATH` to a saved `.ipynb` copy.
- **Static representations & TeX:** Interactive JavaScript charts (Plotly, Bokeh, Vega, ipywidgets, SatyArt interactive views) require a saved static raster (`image/png`, `image/jpeg`, etc.) or self-contained SVG (`image/svg+xml`). Word supports editable fractions, roots, and scripts; other expressions render locally via Matplotlib MathText. Unsupported TeX or missing PDF glyph coverage raises an explicit error rather than silently dropping data.

---

## Privacy & Security

Export runs entirely offline on local files, leaves source `.ipynb` files byte-for-byte intact, disables HTML execution, validates SVG XML via `defusedxml` without external resource loading, enforces MIME-matching Pillow raster decoders, and stages atomic non-overwriting writes. Exports reproduce authored notebook content and may retain metadata embedded in original image assets. See [Security Review](docs/SECURITY.md), [Architecture Blueprint](docs/BLUEPRINT.md), and [Project Progress](docs/PROGRESS.md).

---

## License

SatyPDF is licensed under the [MIT License](LICENSE). Bundled typography (Lora, Source Sans 3, Source Code Pro) is licensed under the [SIL Open Font License](src/satypdf/fonts/ATTRIBUTION.txt).
