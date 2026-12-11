# SatyPDF — One Line. Beautiful Documents.

Export saved Jupyter notebooks to searchable **PDF** and editable **Word (DOCX)** documents.

[![Latest GitHub release](https://img.shields.io/github/v/release/satyearth/satypdf)](https://github.com/satyearth/satypdf/releases/latest)
[![CI](https://github.com/satyearth/satypdf/actions/workflows/tests.yml/badge.svg)](https://github.com/satyearth/satypdf/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/satypdf?color=193E32)](https://pypi.org/project/satypdf/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-193E32)](https://github.com/satyearth/satypdf/blob/main/pyproject.toml)
[![MIT License](https://img.shields.io/badge/license-MIT-193E32)](https://github.com/satyearth/satypdf/blob/main/LICENSE)

SatyPDF reads the saved cells and outputs in your `.ipynb` file and formats them using the **Botanical** theme—without re-running your code or adding watermarks.

---

## Installation

SatyPDF requires **Python 3.11 or later**. Install it in a clean virtual environment (or run `%pip install satypdf` inside a notebook cell):

```shell
python -m venv .venv
# Activate your environment, then run:
pip install satypdf
```

> **Tip for Anaconda users:** Create a dedicated environment (`conda create -n satypdf python=3.12 pip ipykernel`, then `conda activate satypdf`, then `pip install satypdf`) instead of installing into `base`, because SatyPDF requires `Pillow>=13.0.0,<14` which can conflict with older packages in shared environments.

---

## Quick Start & All Six Export Variants

First, **save your notebook with its outputs**, then run `import satypdf` and one export call:

```python
import satypdf

satypdf.export()
```

SatyPDF returns a `pathlib.Path` to the created document and **never overwrites** an existing file (raising `ExportDestinationError` if the target already exists). Pick **one call per target file**:

| Call | Output format | Where it is saved |
| --- | --- | --- |
| `satypdf.export()` | PDF | `<notebook_name>.pdf` beside the saved notebook |
| `satypdf.export("pdf")` | PDF | Same default PDF (`<notebook_name>.pdf`) |
| `satypdf.export("docs")` | Word (`.docx`) | `<notebook_name>.docx` beside the saved notebook |
| `satypdf.export("report.pdf")` | PDF | `report.pdf` in the current working directory |
| `satypdf.export("report.docs")` | Word (`.docx`) | `report.docx` in the current working directory |
| `satypdf.export("report.docx")` | Word (`.docx`) | `report.docx` in the current working directory |

> You can also pass a full path such as `satypdf.export("exports/summary.pdf")` to save into another folder.

---

## Step-by-Step Platform Guides

### 1. Jupyter Notebook

1. **Install:** Run `%pip install satypdf` in a cell (or `pip install satypdf` in your terminal) and restart the kernel if needed.
2. **Run & Save:** Run the cells you want in your document, then save the notebook (`Ctrl+S` / `Cmd+S`).
3. **Import & Export:** In a new cell, run:
   ```python
   import satypdf

   satypdf.export()        # PDF next to your .ipynb
   # or:
   satypdf.export("docs")  # Word (.docx) next to your .ipynb
   ```
4. **Open:** No extra file selection is needed. Click the link printed below the cell or open the `.pdf` / `.docx` file in the same folder as your `.ipynb`.

### 2. JupyterLab

1. **Install:** Run `%pip install satypdf` in a notebook cell (or `pip install satypdf` in your environment).
2. **Run & Save:** Execute your notebook cells and save (`Ctrl+S` / `Cmd+S`).
3. **Import & Export:** Run `import satypdf` followed by `satypdf.export()` (for PDF), `satypdf.export("docs")` (for Word), or a custom filename like `satypdf.export("report.pdf")`.
4. **Open:** JupyterLab detects the active saved notebook automatically. Open the generated file from JupyterLab's **File Browser** sidebar or at the displayed path.

### 3. VS Code Jupyter

1. **Install:** Activate your Python 3.11+ environment, run `pip install satypdf`, and select that Python kernel in VS Code's top-right kernel picker.
2. **Run & Save:** Run your notebook cells and save the `.ipynb` file (`Ctrl+S` / `Cmd+S`).
3. **Import & Export:** Run:
   ```python
   import satypdf

   satypdf.export("report.pdf")   # or satypdf.export("report.docx")
   ```
4. **Open:** VS Code identifies the saved `.ipynb` automatically. Open the exported `.pdf` or `.docx` from VS Code's Explorer sidebar or at the displayed path.

### 4. Google Colab

1. **Install:** In a Colab cell, run:
   ```python
   %pip install satypdf
   ```
2. **Run & Save:** Run your notebook cells so all outputs appear, then download a saved copy using **File → Download → Download .ipynb**.
3. **Import & Export:** In a cell, run:
   ```python
   import satypdf

   satypdf.export()        # PDF
   # or:
   satypdf.export("docs")  # Word (.docx)
   ```
4. **Choose your notebook:** When prompted (`Choose your downloaded .ipynb file.`), select the `.ipynb` file you downloaded in step 2.
5. **Download the document:** Open the **Files** panel on the left sidebar in Colab and download `notebook.pdf` or `notebook.docx` (stored in `/content/`, or your custom filename if you passed one such as `satypdf.export("report.pdf")`).

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/satyearth/satypdf/blob/main/satypdf.ipynb)

### 5. Kaggle

1. **Install:** Turn on Internet in Notebook Settings if needed and run `%pip install satypdf`.
2. **Save & Attach Input:** Save a copy of your `.ipynb` with its outputs and attach it as a **private input** in the Kaggle notebook editor.
3. **Import & Export:** Run `import satypdf` and `satypdf.export()` (or `satypdf.export("docs")`).
4. **Choose the file:** In an interactive session, enter the number shown beside your `.ipynb` file. (In batch sessions, set `os.environ["SATYPDF_NOTEBOOK_PATH"] = "/kaggle/input/.../your_notebook.ipynb"` before calling `export()`.)
5. **Download:** The output is written to `/kaggle/working/<notebook_stem>.pdf` (or `.docx`). Download it from Kaggle's **Output** pane.

### 6. Standalone Python (Scripts & Terminal)

1. **Install:** In your Python 3.11+ environment, run `pip install satypdf`.
2. **Save:** Ensure your target `.ipynb` file is saved on disk with its outputs.
3. **Select & Export:** Run from a folder containing a single `.ipynb`, or set `SATYPDF_NOTEBOOK_PATH` explicitly:
   ```python
   import os
   from pathlib import Path
   import satypdf

   os.environ["SATYPDF_NOTEBOOK_PATH"] = str(Path("notebooks/study.ipynb").resolve())
   output_path = satypdf.export("study.pdf")
   print("Saved to:", output_path.resolve())
   ```
4. **Open:** Open the generated `.pdf` or `.docx` at the printed path (or pass `satypdf.export("docs")` / `satypdf.export("study.docx")` for Word).

---

## Features

- **Botanical layout** with styled headings, code, and tables in both formats.
- **Saved outputs in cell order**, with clear errors for content that cannot be read.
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

Requires Python 3.11 or later. Local exports were verified on Windows with Jupyter Notebook, JupyterLab, and VS Code Jupyter. Users also reported successful PDF and DOCX exports on Colab and Kaggle. See the [usage guide](https://github.com/satyearth/satypdf/blob/main/docs/USAGE.md) and [compatibility matrix](https://github.com/satyearth/satypdf/blob/main/docs/COMPATIBILITY.md) for tested versions and platform limits.

[MIT License](https://github.com/satyearth/satypdf/blob/main/LICENSE) · Developed by [Satya](https://github.com/satyearth) · [Releases](https://github.com/satyearth/satypdf/releases)
