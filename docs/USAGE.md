# SatyPDF Beginner Usage Guide (v1.0.0)

SatyPDF turns a saved Python notebook (`.ipynb`) into a clean **PDF** or editable **Word (`.docx`)** document. It reads the cells and outputs already saved in the notebook—it never re-runs your code and never adds watermarks.

---

## 1. Installation

SatyPDF requires **Python 3.11 or later**.

### Standard virtual environment (recommended)

```shell
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install satypdf
```

### Notebook cell installation

In Jupyter Notebook, JupyterLab, Google Colab, or Kaggle, run:

```python
%pip install satypdf
```

If you had an older version imported earlier in the session, restart the kernel after installing.

### Anaconda / Conda environment

Create a separate environment so SatyPDF's `Pillow>=13.0.0,<14` requirement does not conflict with older packages in `base`:

```shell
conda create -n satypdf python=3.12 pip ipykernel -y
conda activate satypdf
pip install satypdf
python -m ipykernel install --user --name satypdf --display-name "SatyPDF"
```

Select the **SatyPDF** kernel in your notebook editor.

---

## 2. All Six Export Commands

Import `satypdf` once, save your notebook with its outputs, and run **one** export call per output file. SatyPDF returns a `pathlib.Path` pointing to the new file and stops with an error (`ExportDestinationError`) instead of overwriting an existing file.

Suppose your saved notebook is named `Study.ipynb`:

```python
import satypdf

# 1. Default PDF next to the notebook -> Study.pdf
satypdf.export()

# 2. Explicit PDF keyword -> Study.pdf (do not run after #1 without moving/renaming)
satypdf.export("pdf")

# 3. Default Word document next to the notebook -> Study.docx
satypdf.export("docs")

# 4. Custom PDF filename in the current working directory -> report.pdf
satypdf.export("report.pdf")

# 5. Custom Word filename (.docs is normalized to .docx) -> report.docx
satypdf.export("report.docs")

# 6. Custom Word filename with standard .docx -> report.docx
satypdf.export("report.docx")
```

To save into another folder, pass a relative or absolute path such as `satypdf.export("output/week1.pdf")`. To capture the path silently without displaying a preview link in Jupyter, assign it to a variable (`out = satypdf.export()`).

---

## 3. Platform-by-Platform Instructions

### Jupyter Notebook

1. **Install:** Run `%pip install satypdf` in a cell (or `pip install satypdf` in your Python environment).
2. **Run & Save:** Run the cells you want included, then save (`Ctrl+S` / `Cmd+S` or **File → Save Notebook**).
3. **Import & Export:** Run `import satypdf` and `satypdf.export()` (PDF) or `satypdf.export("docs")` (Word).
4. **File selection:** Automatic—Jupyter Notebook detects your active saved `.ipynb` file.
5. **Output location & opening:** Saved right beside your `.ipynb` (or in your current working directory for custom filenames). Click the file link printed below the cell or open it from your folder.

### JupyterLab

1. **Install:** Run `%pip install satypdf` in a cell (or install in your active kernel environment).
2. **Run & Save:** Execute your cells and save (`Ctrl+S` / `Cmd+S`).
3. **Import & Export:** Run `import satypdf` followed by `satypdf.export()` (PDF), `satypdf.export("docs")` (Word), or a custom filename like `satypdf.export("report.pdf")`.
4. **File selection:** Automatic for your active saved notebook.
5. **Output location & opening:** Appears beside the notebook (or in your working directory for custom names). Open it from JupyterLab's **File Browser** on the left or at the displayed path.

### VS Code Jupyter

1. **Install:** Install `satypdf` (`pip install satypdf`) in a Python 3.11+ environment, then pick that environment in VS Code's top-right **Select Kernel** menu.
2. **Run & Save:** Run your cells and save the `.ipynb` file (`Ctrl+S` / `Cmd+S`).
3. **Import & Export:** In a cell, run:
   ```python
   import satypdf

   satypdf.export()
   ```
   Use `satypdf.export("docs")` or `satypdf.export("report.docx")` for Word.
4. **File selection:** Automatic via VS Code's active cell metadata.
5. **Output location & opening:** Written next to the `.ipynb` (or to your custom path). Open it directly from VS Code's Explorer panel.

### Google Colab

Colab cannot read your unsaved browser notebook directly from Python, so you give SatyPDF a downloaded copy:

1. **Install:** Run `%pip install satypdf` in a Colab cell.
2. **Run & Download `.ipynb`:** Run your notebook cells so outputs are visible, then click **File → Download → Download .ipynb** to save the notebook to your computer.
3. **Import & Export:** Run:
   ```python
   import satypdf

   satypdf.export()        # creates PDF
   # or:
   satypdf.export("docs")  # creates Word (.docx)
   ```
   *(Or pass a custom filename like `satypdf.export("my_report.pdf")`.)*
4. **Choose your notebook:** Colab displays a file-upload prompt (`Choose your downloaded .ipynb file.`). Pick the `.ipynb` file you downloaded in step 2.
5. **Download from Files:** Because Colab's single-file picker does not keep the original filename, default exports are named **`notebook.pdf`** or **`notebook.docx`** inside `/content/`. Open the **Files** folder icon on Colab's left sidebar, click the three dots (`⋮`) next to the generated file, and choose **Download**.

### Kaggle

1. **Install:** Enable Internet in Kaggle's Notebook Settings if disabled, then run `%pip install satypdf`.
2. **Save & Attach as Input:** Save a copy of your `.ipynb` with outputs and attach it as a **private input** in the Kaggle editor.
3. **Import & Export:** Run `import satypdf` and `satypdf.export()` (or `satypdf.export("docs")`).
4. **Select the file:**
   - **Interactive session:** Kaggle prints a numbered list of `.ipynb` files in `/kaggle/working` and `/kaggle/input`. Type the number beside your notebook and press Enter.
   - **Batch / Save Version run:** Set `SATYPDF_NOTEBOOK_PATH` first:
     ```python
     import os
     import satypdf

     os.environ["SATYPDF_NOTEBOOK_PATH"] = "/kaggle/input/my-notebook/study.ipynb"
     satypdf.export()
     ```
5. **Download:** Files are written to `/kaggle/working/<notebook_stem>.pdf` (or `.docx`). Download them from Kaggle's **Output** pane.

### Standalone Python (Windows, macOS, Linux)

1. **Install:** Activate your Python 3.11+ environment and run `pip install satypdf`.
2. **Save:** Save your `.ipynb` notebook with its outputs on disk.
3. **Run Python script:** If your working directory has only one `.ipynb`, `satypdf.export()` finds it automatically. Otherwise, set `SATYPDF_NOTEBOOK_PATH`:
   ```python
   import os
   from pathlib import Path
   import satypdf

   os.environ["SATYPDF_NOTEBOOK_PATH"] = str(Path("notebooks/Study.ipynb").resolve())
   pdf_path = satypdf.export()                  # Study.pdf next to Study.ipynb
   docx_path = satypdf.export("report.docx")    # report.docx in current directory
   print(pdf_path.resolve(), docx_path.resolve())
   ```
4. **Open:** Open the generated PDF or DOCX at the printed path.

---

## 4. Troubleshooting

- **File already exists (`ExportDestinationError`):** Pass a new filename (like `satypdf.export("study_v2.pdf")`) or delete/move the old output file first.
- **Notebook not found or ambiguous (`NotebookNotFoundError` / `NotebookAmbiguousError`):** Save your notebook first, make sure the export cell runs in the notebook's own kernel, or set `SATYPDF_NOTEBOOK_PATH` explicitly.
- **Outputs look stale (`NotebookUnsavedError` or freshness warning):** Save the notebook (`Ctrl+S` / `Cmd+S`) after running cells, then export to a fresh filename.
- **Interactive charts or widgets:** Plotly, Bokeh, Vega, or ipywidgets outputs need a static PNG/SVG/HTML table fallback saved in the cell output.
- **Missing glyphs or complex scripts in PDF:** Use DOCX (`satypdf.export("docs")`) and open it in Word/LibreOffice with fonts installed for your script.
- **JupyterLite:** Use a native Python 3.11+ kernel; browser-only Pyodide kernels are not supported.
