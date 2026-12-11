# SatyPDF blueprint

## Goal

Convert saved Python notebooks to polished PDF and editable DOCX documents
without changing notebook execution state. Output order follows notebook cell
order, and each code cell's saved outputs follow that cell.

## Repository structure and stack

| Path | Purpose |
| --- | --- |
| `src/satypdf/` | Export API, filename parsing, saved notebook discovery and extraction |
| `src/satypdf/design/` | Botanical V2 tokens, typography, syntax highlighting, saved MIME handling, and equation support |
| `src/satypdf/render/` | Separate PDF and DOCX renderers |
| `src/satypdf/fonts/` | Bundled font faces, attribution and licenses |
| `tests/` | Unit and regression tests, plus an opt-in frontend smoke harness |
| `examples/` | Three synthetic saved notebooks, approved exports, and showcase generators |
| `docs/` | Design, compatibility, security and progress records |
| `dist/` | Locally generated wheel and source distribution, excluded from Git |

The package runs on Python 3.11 or later. It reads kernel context from IPython
when the frontend already loaded it. nbformat validates saved notebooks. Markdown-it-py
and Pygments provide Markdown parsing and syntax highlighting. Pillow,
defusedxml and resvg-py validate or prepare images. Matplotlib MathText and
latex2mathml handle equations. ReportLab writes PDF, and python-docx writes
DOCX. Hatchling builds distributions, pytest runs tests, and Ruff lints the
project.

## Package boundaries

- `__init__.py`: Expose the locked `export` entry point and package version.
- `api.py`: Detect and extract the saved source, dispatch the locked formats,
  and publish complete documents without overwriting an existing destination.
- `detection.py`: Resolve an explicit saved path, the active kernel's validated
  local path, or the only notebook in a standalone process's directory.
- `notebook_context.py`: Read editor and kernel identity clues available in the
  running process. Cell IDs can corroborate a path or reveal a conflict.
- `extraction.py`: Validate the saved notebook, retain cells in source order,
  omit standalone export calls and explicitly tagged export cells, and retain
  the original MIME bundles for the remaining saved outputs.
- `arguments.py`: Parse format-only and custom filename arguments into a
  normalized output format and path.
- `errors.py`: Provide specific errors for unsupported inputs, missing or
  ambiguous notebooks, unreadable saved content, math and destination conflicts.
- `design/`: Shared Botanical tokens, typography, syntax highlighting,
  Markdown and HTML parsing, MIME classification, local SVG preparation,
  editable Word math, and MathText fallback.
- `render/pdf.py` and `render/docx.py`: Independent ReportLab and `python-docx`
  renderers that use the shared design primitives. PDF and DOCX are the only
  output formats.

## Export data flow

Discovery establishes the local `.ipynb` source. Argument parsing resolves the
destination and output format. Extraction validates the saved document or
uses the checked snapshot from discovery. It preserves the order of cells and
outputs and retains original MIME bundles through extraction. A renderer
selects a supported static representation for each output and applies shared
presentation rules. The renderer writes to a staging directory, then the API
publishes the completed file without replacing an existing destination.

## Botanical design engine

Botanical is the sole permanent design system. Its V2 palette is paper
`#FCFAF5`, forest `#193E32`, sage `#EDEFE7`, terracotta `#B56B4D`, and text
`#28382E`. Bundled Lora, Source Sans 3, and Source Code Pro static fonts are
licensed under the SIL Open Font License. PDF embeds font subsets. DOCX embeds
the full faces used by Word and supplies alternate family names for readers
that substitute fonts.

Both renderers format code, tables, Markdown, outputs, math, images, page
dimensions, spacing, and page numbers from shared design tokens. Code uses
genuine monospace typography, syntax highlighting, line numbers, row split
padding, and minimal In/Out labels. Tables use proportional content-aware column
widths, forest headers aligned with their columns, alternating rows, horizontal
separators and right-aligned numeric cells; table headers repeat on page breaks.
Short compact code/output groups stay together when they fit. Longer blocks and
multi-line outputs split with continuous line numbers, split padding, and
indented continuations. Wide tables split into column groups and repeat the
first column to keep row context. Nested Markdown lists and table column
alignments preserve hierarchy across both formats. PDF keeps headings and labels
with the start of splittable content when partial-page space allows. Word uses
fixed table grid layouts, non-splitting normal rows, and minimum line heights
for images and raster equations. The footer contains only centered page numbers.

The PDF and Microsoft Word showcases are the visual review samples. The
notebook title is styled in place when it matches an authored heading. When
the notebook has no title, the exact filename stem supplies it.

The Word renderer emits native Office Math for a supported subset including
fractions, roots and scripts. For other expressions it uses local MathText as
the PDF renderer does. MathText supports a subset of TeX. A saved PNG or JPEG
is reused directly. Other supported rasters are decoded locally. Self-contained
SVG is validated and rendered using resvg without filesystem resource
resolution or system font scanning. External references, executable content,
animated images, interactive-only displays, and unsupported MIME data produce
diagnostics with the relevant saved cell and output positions.

HTML table spans are presented as a rectangular grid. Multiple flat tables,
original captions and surrounding text retain their order. Unsupported nested
tables and expanded grids above 250,000 cells are reported. Saved rasters are
validated with the decoder declared by the MIME bundle. Static representations
from visualization libraries share the same pipeline. SatyPDF never runs
charting or ML libraries to recreate saved outputs.

## Notebook environment findings

There is no portable notebook-kernel API that returns the active front-end
document path and its unsaved cell/output state. A kernel connection file
identifies a kernel, not the browser/editor document. Jupyter Server can expose
session-to-path mappings through its authenticated local REST API, but server
URL, authentication, deployment, and session details vary; hosted notebook
environments may not expose that API to the kernel at all. Querying it would
also add implicit network behavior.

Discovery resolves saved files only. A local VS Code cell URI supplies the
active editor path. Jupyter's kernel launch path usually identifies the
notebook. A live cell ID saved only in a different neighboring notebook
signals a conflict. If the launch path disappears, a uniquely matching saved
cell can identify an in-folder rename. An unknown cell ID alone is compatible
with a new, unsaved cell in the selected notebook.

The exporter reads one valid snapshot from the selected path. It warns when the last identifiable execution count differs from disk. A normal result uses the notebook display hook once. Explicit hosted selection and default output folders live in hosted.py. Feedback formatting lives in feedback.py. Export source, execution history,
and frontend save timing do not gate export of a valid snapshot. If a
snapshot is temporarily unreadable, a bounded retry waits for the same path
to change. [Jupyter cell execution](https://raw.githubusercontent.com/jupyterlab/jupyterlab/main/packages/cells/src/widget.ts)
[VS Code execution metadata](https://raw.githubusercontent.com/microsoft/vscode-jupyter/main/src/kernels/execution/cellExecution.ts)

The exporter uses metadata in the kernel process. It does not open a server
connection, read Jupyter credentials, run frontend JavaScript, or install a
frontend extension. Use `SATYPDF_NOTEBOOK_PATH` for an explicitly selected
saved copy when no reliable path is available. See the
[compatibility matrix](COMPATIBILITY.md) for platform evidence and known gaps.

An empty saved output list is preserved as empty. A file-only reader cannot
reliably tell whether that means a cell legitimately produced no output or
whether newer output exists only in unsaved frontend state; users must save the
notebook before export.

## Public API

```python
import satypdf

satypdf.export()
satypdf.export("pdf")
satypdf.export("docs")
satypdf.export("analysis.pdf")
satypdf.export("analysis.docs")
satypdf.export("analysis.docx")
```

`export` takes at most one positional argument and returns a `pathlib.Path`.
Run one call per export. Calls that resolve to the same destination require a
different filename once the first output exists.

- No argument selects PDF.
- `pdf` selects a sibling `.pdf` using the source notebook's stem.
- `docs` selects a sibling `.docx` using the source notebook's stem.
- A custom filename selects its format by extension; supported extensions are
  `.pdf`, `.docs`, and `.docx`.
- `.docs` is normalized to `.docx`; unknown or missing extensions fail
  explicitly.
- Rendering finishes before publication starts. Windows uses a no-replace
  rename and POSIX prefers a hard link. Filesystems without hard links use
  exclusive creation and remove an incomplete copy on a handled interruption.
  A process kill or power loss can leave a partial copy on that fallback.

## Privacy and security

Export works locally and leaves source notebooks byte-for-byte intact. It
executes neither notebook code nor embedded JavaScript. Markdown is parsed
with HTML disabled. Saved HTML output is converted to static text and tables.
SVG validation blocks external resources and active elements. Raster decoders
are selected from the declared MIME type, and image dimensions and expanded
table grids have limits. The public API accepts explicitly selected local
paths and rejects network shares and ambiguous notebook sources.

The runtime uses no API keys, telemetry, or network lookups. Outputs can
retain private text from the notebook and metadata from embedded originals.
The release audit reviews the shipped examples and artifacts separately.
[Security review](SECURITY.md)

## Dependency compatibility

The release requires Python 3.11 or later and `Pillow>=13.0.0,<14`. Because
shared environments (such as Anaconda `base`) or older `streamlit` pins
(`1.40.0`–`1.50.0` requiring `pillow<12,>=7.1.0`) conflict with Pillow 13.x,
install SatyPDF into a clean isolated virtual or conda environment.
Hatchling builds the wheel and source distribution, both with the Botanical
font files and licenses. See the [runtime matrix](COMPATIBILITY.md#runtime-and-operating-system-checks)
for clean-install results. The PDF fallback also uses licensed DejaVu faces
from the declared Matplotlib distribution.

The [security review](SECURITY.md) records the dependency advisory checks,
the reason for the Python minimum, and the local data boundaries.

## Verification and limits

Windows `0.2.1` release verification covered Python 3.11.18, 3.12.10,
3.13.18 and 3.14.10. All 73 tests passed in each environment, including clean
wheel installations, clean production PyPI installation (`satypdf==0.2.1`),
SHA-256 verification across PyPI and GitHub Release `v0.2.1` artifacts,
offline six-call API checks, edge-case API checks, Ruff, `pip check`, Twine
strict checks on the `0.2.1` wheel and source distribution, README Markdown and
external URL checks, and isolated `pip-audit` scans across all runtime
environments and `pyproject.toml` dependencies. Visual verification covers the
regenerated two-page PDF showcases, a six-page complex stress-test PDF, OOXML
plus headless Edge visual renders of all DOCX showcases and stress-test pages,
and repeatable collision-free local execution plus self-export of
`satypdf.ipynb`. Native Microsoft Word COM automation timed out at 25s, so
interactive Microsoft Word pagination confirmation for the updated DOCX renders
remains pending. Existing releases, tags, and local distribution archives
remain preserved.

Real saved-file export was verified on Windows in Jupyter Notebook, JupyterLab
and VS Code Jupyter. Linux, macOS and hosted Colab and Kaggle remain unverified.
Live content is unsupported. Save the notebook with its outputs before export.
Interactive charts need a static MIME representation. MathText and editable
Word equations each cover a subset of TeX. PDF glyph coverage depends on
the bundled and fallback fonts. [Compatibility matrix](COMPATIBILITY.md)

## Completed phases and roadmap

The package foundation, Botanical V2 design, PDF engine, DOCX engine, platform
compatibility, `v0.1.0` release, post-`v0.1.0` document structure and layout
optimization, GitHub releases through `v0.2.2`, and production PyPI
publication of `satypdf 0.2.1` and `satypdf 0.2.2` are complete. See the
[progress record](PROGRESS.md) for post-publication verification.

Future verification can extend to Linux, macOS and hosted notebooks. Any
future live-content work needs a supported frontend mechanism consistent
with local processing. The [progress record](PROGRESS.md) details the
completed checks and publication steps.

