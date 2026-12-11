# Compatibility

SatyPDF exports saved local notebook files. In normal local Jupyter and
VS Code usage, save the notebook with its outputs and call `satypdf.export()`.
Display the returned path to see the exported document. Assigning it keeps the cell quiet. To include newer work, save again and
choose a fresh destination. Missing files, invalid snapshots, and conflicting
notebook paths are errors.

## Real-user testing

The user reported successful PDF and DOCX exports with the validated RC3 candidate in Jupyter Notebook, JupyterLab, VS Code Jupyter, Google Colab and Kaggle. Colab and Kaggle used saved-file selection. The table below records independent checks. The desktop CI matrix exercises the package on three operating systems and does not launch hosted notebook services.

## Independently checked notebook platforms

| Frontend | OS and Python | Automatic detection | Saved export | Live export | PDF and DOCX | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| Jupyter Notebook 7.6.6 | Windows, Python 3.12.14 | Local kernel launch path | Verified | Unsupported | Both verified | RC3 browser verified all six calls and retrieved the exact output through each link |
| JupyterLab 4.6.7 | Windows, Python 3.12.14 | Local kernel launch path | Verified | Unsupported | Both verified | RC3 browser verified all six calls and retrieved the exact output through each link |
| VS Code, Jupyter 2025.9.1 | Windows, Python 3.12.14 | Active local cell URI | RC3 verified | Unsupported | PDF and DOCX verified | The installed RC3 wheel exported the active saved notebook with a second notebook beside it. Each cell displayed one success result. Both documents contained the selected source. |
| Google Colab | Hosted Linux, Python varies | Active document unavailable to the local adapter | Can use an explicitly selected local copy with outputs in a supported environment | Unsupported | Supported by shared renderer | Local adapter tested. Hosted execution requires an authenticated runtime. |
| Kaggle Notebooks | Hosted Linux, Python varies | Active document unavailable to the local adapter | Can use an explicitly selected local copy with outputs | Unsupported | Supported by shared renderer | Adapter tests only, hosted runtime untested |

In Jupyter, a missing launch path can be resolved within the original directory
when exactly one saved notebook contains the active cell ID. A known
conflicting neighboring notebook raises an error. Shared kernels across
folders and copies with identical IDs can provide indistinguishable metadata.
Use a dedicated kernel for each notebook and check the reported path after rename recovery.
An ambiguous rename, moved file, or unsupported editor can use the explicit
saved-file workflow.

For a downloaded copy, place the saved `.ipynb` on the machine that runs SatyPDF
and set `SATYPDF_NOTEBOOK_PATH` to its path. To export alongside a read-only
source, pass a destination filename or path in a writable directory.

Since 0.2.3rc1, SatyPDF uses an already loaded IPython shell when available.
Installation does not require updating IPython or its dependencies. Use a
vendor-supported, patched frontend environment.

- **Colab.** Download the .ipynb with outputs from the File menu. The public single-file picker copies it into a temporary directory in the current runtime. The picker does not expose the original filename. Default outputs are /content/notebook.pdf and /content/notebook.docx. Download from Files.
- **Kaggle.** Attach the saved .ipynb as private input. In interactive sessions choose its number, even when only one file is listed. Default outputs use the selected stem in /kaggle/working. Batch runs can select the source with SATYPDF_NOTEBOOK_PATH. Download from the Output pane.

RC3 adapter checks use simulated platform APIs. Hosted runtime verification requires an authenticated session.
[Colab files](https://colab.research.google.com/notebooks/io.ipynb)
[Kaggle notebooks](https://www.kaggle.com/docs/notebooks)

The frontend smoke harness in `tests/platform_frontend_smoke.py` uses an
isolated loopback Jupyter server and a Playwright browser profile. The review
used IPykernel 7.4.0, concurrent notebooks and kernels, names containing spaces
and Unicode, and saved SatyArt PNG and SVG output. The optional
`--satyart-notebook tests/fixtures/satyart-static.ipynb` argument reuses that
synthetic saved chart fixture.
The VS Code smoke used the same saved fixture in an isolated editor profile
with its shared storage redirected to the workspace.

## Runtime and operating system checks

| Operating system | Python | Status |
| --- | --- | --- |
| Windows x64 | 3.11–3.14 | RC3 CI passed. Fresh wheel installs on 3.11.18 and 3.14.10, upgrades from RC2 on 3.13.18 and dedicated conda 3.12.16. All six calls passed offline in each environment. |
| Linux (Ubuntu runner) | 3.11–3.14 | RC3 CI installation, dependency checks, Ruff and pytest passed |
| macOS (GitHub runner) | 3.11–3.14 | RC3 CI installation, dependency checks, Ruff and pytest passed |
| JupyterLite/Pyodide | Unsupported | The required resvg-py and patched Pillow distributions lack compatible WebAssembly wheels on PyPI |

The PDF renderer can use embeddable Windows fonts for CJK text and common
monochrome emoji. Coverage depends on installed faces. Hindi text was
verified in Word. PDF shaping for Devanagari and complex emoji sequences
remains unsupported. Use DOCX for these scripts.

Bundled Botanical faces and Matplotlib's DejaVu fallback are available
across installed platforms. Windows-specific fallback adds a limited set of
embeddable installed TrueType fonts. RC3 also tries WenQuanYi Zen Hei on Linux and Arial Unicode on macOS when installed and embeddable. ReportLab's font shaping needs a separate HarfBuzz and text
extraction validation pass before complex-script PDF support can be claimed.

POSIX hard-link failures were simulated. The exclusive-copy fallback preserves
existing files and removes its own incomplete file on handled interruption.
A force-kill or power loss during the copy can leave an incomplete file.

Earlier Windows tests covered clean wheel installs, all six public calls offline,
Unicode and space-containing paths, destination collisions, temporary cleanup,
embedded fonts, and both renderers across Python 3.11.18, 3.12.10, 3.13.18,
and 3.14.10, along with sequential local validation of `satypdf.ipynb`. PDF
showcases and OOXML/Edge-rendered DOCX previews match at two pages each (and
six pages on the stress-test notebook). For 0.2.3rc1, inspected three
PDF pages and three pages rendered by Word from a read-only DOCX copy
of a synthetic reliability fixture. Live hosted Google Colab execution
also remains unverified in the absence of an authenticated Colab browser session.

The release requires Python 3.11 or later. Both distributions declare
`Requires-Python: >=3.11`, and pip rejects them on Python 3.10. The verified
Python 3.11–3.14 environments — plus a clean isolated production PyPI install
(`pip install --no-cache-dir satypdf==0.2.1` with offline 6-call export
checks) — use Pillow 13.x (`Pillow>=13.0.0,<14`).
[Security review](SECURITY.md)

### Shared environments and Pillow

Because SatyPDF requires `Pillow>=13.0.0,<14` (excluding `GHSA-78g4-xqwv-q3g8`),
installing it directly into shared or Anaconda `base` environments that hold
older Pillow pins can trigger resolver conflicts. In particular, historical
`streamlit` releases (`1.40.0`–`1.50.0`) declare `pillow<12,>=7.1.0`
(`streamlit 1.68.0` uses `pillow<14,>=9.2.0`). Install SatyPDF in a clean
virtual environment (`python -m venv .venv`) or a dedicated conda environment
and leave Anaconda `base` untouched.

`resvg-py` remains required to render previously supported saved SVGs.
Making it optional would remove SVG export from a normal installation and
would not solve Pillow's WebAssembly compatibility gap. PyCharm and DataSpell remain unverified.

[RC3 cross-platform CI results](https://github.com/satyearth/satypdf/actions/runs/48727425493)

## Live retrieval investigation

Jupyter kernels receive individual execution requests. Their in-memory history
does not describe the full current document, cell order, attachments or all
display outputs. JupyterLab's frontend model exposes a document snapshot to
frontend extensions. Jupyter Server's session API can associate a document with
a kernel, and its Contents API represents the saved file. SatyPDF uses the
current execution metadata already in the kernel. It does not connect to the
server or obtain credentials. [Jupyter messaging](https://jupyter-client.readthedocs.io/en/latest/messaging.html)
[JupyterLab notebook model](https://jupyterlab.readthedocs.io/en/stable/api/interfaces/notebook.INotebookModel.html)
[Jupyter Server REST API](https://jupyter-server.readthedocs.io/en/stable/developers/rest-api.html)

VS Code makes notebook cells and outputs available to extensions in the editor
host. The Python kernel receives an execution request with cell metadata, which
can identify a local file but cannot provide the editor's whole model. [VS Code notebook extension API](https://code.visualstudio.com/api/extension-guides/notebook)

Colab identifies its internal notebook message interface as private. Kaggle
documents notebook files and saved outputs, but the compatibility investigation
did not establish a supported kernel API for retrieving the complete unsaved
editor model. The package does not use those private or hosted interfaces.
[Colab maintainer guidance](https://github.com/googlecolab/colabtools/issues/2501)
[Kaggle notebooks](https://www.kaggle.com/docs/notebooks)
