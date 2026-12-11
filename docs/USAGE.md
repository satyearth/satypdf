# Export a saved notebook

SatyPDF reads the cells and outputs stored in a Python notebook and writes a Botanical PDF or editable Word document. Save the notebook after running the cells whose outputs you want to include.

## Install in your kernel

Use Python 3.11 or later. For this approval candidate, run `%pip install /path/to/satypdf-1.0.0-py3-none-any.whl` in a notebook cell, replacing the path with the supplied wheel. After publication, use `%pip install satypdf==1.0.0`. Restart the kernel if it previously imported another version.

In Anaconda, create a dedicated environment with `conda create -n satypdf python=3.12 pip ipykernel`, then run `conda activate satypdf`. Install the wheel there with `python -m pip install "path/to/wheel.whl"`, using its actual filename. Register the kernel with `python -m ipykernel install --user --name satypdf --display-name "SatyPDF"`. Select that kernel in your editor. Isolation avoids conflicts with older Pillow requirements in shared environments.

## Choose one export

Run `import satypdf` once. For a local notebook named `Study.ipynb`, the six calls give these results.

| Call | Document |
| --- | --- |
| `satypdf.export()` | `Study.pdf` beside the notebook |
| `satypdf.export("pdf")` | Same default PDF |
| `satypdf.export("docs")` | `Study.docx` beside the notebook |
| `satypdf.export("report.pdf")` | `report.pdf` in the working directory |
| `satypdf.export("report.docs")` | `report.docx` in the working directory |
| `satypdf.export("report.docx")` | Same named Word document |

Run one call per destination. A bare call displays the result in the notebook. To reuse the path, assign `output = satypdf.export()`. Display `output` in a cell to see its location. An absolute destination selects another writable directory.

## Jupyter Notebook and JupyterLab

Save the active notebook with its outputs and run the export cell in its own kernel. Click the filename when a link appears, or open the displayed absolute path on the machine running the kernel.

## VS Code Jupyter

Open a local .ipynb, select the Python kernel where SatyPDF is installed, save the file, and run the export cell. Open the resulting document at the displayed path.

## Google Colab

1. Save the notebook with its outputs. Use **File → Download → Download .ipynb**.
2. Install SatyPDF in the runtime, import it, and call `satypdf.export()` or `satypdf.export("docs")`.
3. Choose the downloaded notebook in the file picker. The kernel needs your saved copy because the editor does not expose a supported complete live snapshot.
4. Download the result from the **Files** pane. The single-file picker supplies content without the original filename, so the defaults are `/content/notebook.pdf` and `/content/notebook.docx`. Pass a filename such as `"field-notes.pdf"` for a named export.

## Kaggle

1. Save a copy of your .ipynb with outputs. Attach the saved file as private input in the notebook editor.
2. In an interactive session, import SatyPDF and run the export call. Choose the number beside the intended file. Selection is required even for a single file because an attached notebook can differ from the active editor document.
3. Download the default output from `/kaggle/working` through the **Output** pane. The filename uses the selected notebook’s stem.
4. In batch sessions, set `SATYPDF_NOTEBOOK_PATH` to the intended input before exporting.

## Standalone Python on Windows, Linux or macOS

Use the same calls in a Python script. Start in a directory containing exactly one saved .ipynb or explicitly select the source before the export. For example, on any supported desktop OS:

```python
import os
from pathlib import Path
import satypdf

os.environ["SATYPDF_NOTEBOOK_PATH"] = str(Path("notebooks/Study.ipynb").resolve())
print(satypdf.export("report.docx").resolve())
```

## If an export needs attention

- **File already exists.** Choose a new output filename. Two of the default calls produce the same PDF.
- **Source missing or ambiguous.** Save and name the notebook. Check which kernel is active. Restart a dedicated kernel or explicitly select the saved file.
- **Outputs look old.** Save the notebook after its latest execution, then export to a fresh filename. A changed execution count can signal newer work in the editor.
- **Cannot write the document.** Choose a writable local folder. Hosted default destinations are listed above.
- **Interactive chart or widget.** Save a static PNG or SVG representation before export. The exporter reads stored representations without executing cells.
- **Missing glyph or complex script.** Use DOCX and a reader with fonts for the script. PDF shaping and emoji sequence coverage are limited.
- **JupyterLite.** Use a native Python kernel. The required rendering dependencies do not support the browser-only environment.
