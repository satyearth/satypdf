# SatyPDF

SatyPDF turns saved Python notebooks into publication-quality PDF and editable
DOCX documents. It keeps cell order and places each saved output below its code.

Botanical V2 provides searchable PDF code, editable Word code and tables,
supported editable equations, and pagination for long cells and wide tables.
Exports are free of promotional branding and preserve static charts and images.

## Installation

Version 0.1.0 requires Python 3.11 or later. Install from a source checkout or
an unpacked source distribution using the environment that runs your notebook.

```shell
python -m pip install .
```

## Quick start

Add this cell, save the notebook with its outputs, then run the cell. The PDF
is written next to the notebook using its filename stem.

```python
import satypdf

satypdf.export()
```

## Export calls

Run one call per export. The first two examples target the same PDF. The last
two normalize to the same DOCX destination.

```python
import satypdf

satypdf.export()
satypdf.export("pdf")
satypdf.export("docs")
satypdf.export("analysis.pdf")
satypdf.export("analysis.docs")
satypdf.export("analysis.docx")
```

Pass at most one positional argument. With no argument, the source notebook's
sibling `.pdf` is the destination. `pdf` and `docs` use the source stem and
write a sibling document. A custom path selects PDF or DOCX by extension,
with `.docs` normalized to `.docx`. The function returns a `Path`.
An existing destination raises `ExportDestinationError` and keeps the original
file. Standalone export cells are omitted automatically. Tag other export-only
cells with `satypdf-export` to omit them explicitly.

## Showcases

| Synthetic example | Saved notebook | PDF | Editable DOCX |
| --- | --- | --- | --- |
| Botanical field journal | [Notebook](examples/botanical-showcase.ipynb) | [PDF](examples/botanical-showcase.pdf) | [DOCX](examples/botanical-showcase.docx) |
| Referral turnaround analytics | [Notebook](examples/data-analytics-showcase.ipynb) | [PDF](examples/data-analytics-showcase.pdf) | [DOCX](examples/data-analytics-showcase.docx) |
| Building energy model | [Notebook](examples/machine-learning-showcase.ipynb) | [PDF](examples/machine-learning-showcase.pdf) | [DOCX](examples/machine-learning-showcase.docx) |

[PDF first-page preview](examples/botanical-showcase.pdf-preview.png) ·
[Microsoft Word first-page preview](examples/botanical-showcase.docx-preview.png)

The sample notebooks are saved export fixtures with code excerpts and
prefilled outputs. Export them directly without running the excerpt cells.

## Compatibility and limits

Jupyter Notebook 7, JupyterLab 4, and VS Code Jupyter with a local kernel were
verified on Windows. Windows runtime tests cover Python 3.11–3.14. Hosted Colab,
hosted Kaggle, Linux and macOS remain unverified.
[Full compatibility matrix](docs/COMPATIBILITY.md)

- Export reads the saved snapshot. Save the notebook again after editing or
  running cells. If SatyPDF cannot identify the file, point
  `SATYPDF_NOTEBOOK_PATH` to the intended saved copy. This also works with a
  downloaded notebook and its saved outputs. Outside a kernel, SatyPDF can use
  the only notebook in the current working directory.
- Interactive charts, including SatyArt charts, require a saved static raster
  or self-contained SVG representation. Tables preserve saved values, subject
  to the supported grid size. Data truncated by the notebook stays truncated.
- Supported Markdown and saved TeX render locally. Word accepts editable
  fractions, roots and scripts in supported expressions. MathText covers a
  subset of TeX for raster fallback. Unsupported expressions raise an error.
- Unicode coverage depends on the bundled PDF fonts and glyph fallbacks.
  Unsupported PDF glyphs raise an error. Other DOCX editors may substitute
  fonts or paginate differently from Microsoft Word.

## Privacy

Export reads local files and leaves the notebook byte-for-byte intact. It
neither runs notebook cells or embedded JavaScript nor contacts a server.
Exports include authored content and can retain metadata in embedded originals.
[Security review](docs/SECURITY.md)

## License

SatyPDF uses the [MIT license](LICENSE). Bundled fonts use the
[SIL Open Font License](src/satypdf/fonts/ATTRIBUTION.txt).

