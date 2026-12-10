# SatyPDF

Export saved Jupyter notebooks to searchable **PDF** and editable **Word (DOCX)** documents.

[![PyPI](https://img.shields.io/pypi/v/satypdf?color=193E32)](https://pypi.org/project/satypdf/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-193E32)](https://github.com/satyearth/satypdf/blob/main/pyproject.toml)
[![MIT License](https://img.shields.io/badge/license-MIT-193E32)](https://github.com/satyearth/satypdf/blob/main/LICENSE)

## Export a notebook

Save your notebook with its outputs, then run this in a cell.

```python
import satypdf

satypdf.export()
```

Choose one call per destination. SatyPDF returns the output path and refuses to overwrite existing files.

- `satypdf.export()` — PDF beside the notebook.
- `satypdf.export("pdf")` — Same PDF, with an explicit format.
- `satypdf.export("docs")` — DOCX beside the notebook.
- `satypdf.export("report.pdf")` — Custom PDF filename.
- `satypdf.export("report.docs")` — Custom DOCX, saved as `report.docx`.
- `satypdf.export("report.docx")` — Custom DOCX with the standard extension.

Default filenames use the notebook’s name. Custom paths are relative to the working directory unless absolute. Set `SATYPDF_NOTEBOOK_PATH` to select a saved `.ipynb` explicitly.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/satyearth/satypdf/blob/main/satypdf.ipynb)

## Features

- **Botanical layout** with styled headings, code, and tables in both formats.
- **Saved outputs in cell order**, with errors for content that cannot be read.
- **Local export** without re-running cells or adding watermarks.

## Showcase

<a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.pdf"><img src="https://raw.githubusercontent.com/satyearth/satypdf/main/examples/botanical-showcase.pdf-preview.png" alt="First page of the Botanical PDF showcase" width="46%"></a>
<a href="https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.docx"><img src="https://raw.githubusercontent.com/satyearth/satypdf/main/examples/botanical-showcase.docx-preview.png" alt="First page of the Botanical Word showcase" width="46%"></a>

| Showcase | Source | Documents |
| --- | --- | --- |
| Botanical field journal | [Notebook](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.pdf) · [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/botanical-showcase.docx) |
| Referral turnaround | [Notebook](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.pdf) · [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/data-analytics-showcase.docx) |
| Building energy model | [Notebook](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.ipynb) | [PDF](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.pdf) · [DOCX](https://github.com/satyearth/satypdf/blob/main/examples/machine-learning-showcase.docx) |

## Compatibility

Requires Python 3.11 or later. Local exports were verified on Windows with Jupyter Notebook, JupyterLab, and VS Code Jupyter. Hosted Colab remains unverified. See the [compatibility matrix](https://github.com/satyearth/satypdf/blob/main/docs/COMPATIBILITY.md) for tested versions and platform limits.

[MIT License](https://github.com/satyearth/satypdf/blob/main/LICENSE) · Developed by [Satya](https://github.com/satyearth) · [Releases](https://github.com/satyearth/satypdf/releases)
