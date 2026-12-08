# Compatibility

SatyPDF exports saved local notebook files. A missing or unidentifiable file
produces an error. If the current execution conflicts with the saved snapshot,
save the notebook with its outputs and retry. The exporter cannot detect every
editor-only change, including unsaved Markdown edits or cleared outputs.

## Notebook platforms

| Frontend | OS and Python | Automatic detection | Saved export | Live export | PDF and DOCX | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| Jupyter Notebook 7.6.5 | Windows, Python 3.12.10 | Local launch path and matching saved cell ID | Verified | Unsupported | Both verified | Real frontend, all six public calls |
| JupyterLab 4.6.6 | Windows, Python 3.12.10 | Local launch path and matching saved cell ID | Verified | Unsupported | Both verified | Real frontend, all six public calls, stale-output rejection and saved rename |
| VS Code 1.149.0, Jupyter 2025.9.1 | Windows, Python 3.12.10 | Local cell URI when supplied, with a saved source match | Verified | Unsupported | Both verified | Real editor, local kernel, all six public calls |
| Google Colab | Hosted Linux, Python varies | Active document unavailable to the local adapter | Can use an explicitly selected local copy with outputs in a supported environment | Unsupported | Supported by shared renderer | Local adapter tested, hosted runtime untested, older published kernel pins excluded |
| Kaggle Notebooks | Hosted Linux, Python varies | Active document unavailable to the local adapter | Can use an explicitly selected local copy with outputs | Unsupported | Supported by shared renderer | Adapter tests only, hosted runtime untested |

In Jupyter, a missing launch path can be resolved within the original directory
when there is one local saved candidate with a matching cell ID and source.
Isolated kernels provide the clearest identity. A different cell ID in a shared
kernel is rejected. Exact notebook copies may retain the same IDs. Check the
path shown in the diagnostic when reusing or sharing a kernel. An ambiguous
rename, moved file, or unsupported editor can use the explicit saved-file
workflow.

For a downloaded copy, place the saved `.ipynb` on the machine that runs SatyPDF
and set `SATYPDF_NOTEBOOK_PATH` to its path. To export alongside a read-only
source, pass a destination filename or path in a writable directory.

Phase 5 tested IPython 7.34.0 and IPykernel 6.17.1 locally. The release now
requires IPython 8.10 or later because the older pin has a published advisory.
Use the saved-copy workflow in a supported local environment if Colab supplies
the older pin. [Colab dependency declarations](https://github.com/googlecolab/colabtools/blob/main/setup.py)
[Security review](SECURITY.md)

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
| Windows x64 | 3.11.18, 3.12.10, 3.13.18, 3.14.10 | 73 tests passed in each v0.2.1 wheel/workspace environment |
| Linux | None tested | No WSL Linux distribution configured on the verification host (`wsl --status` unavailable) |
| macOS | None tested | No macOS host available |

The Windows tests cover clean wheel installs, all six public calls offline,
Unicode and space-containing paths, destination collisions, temporary cleanup,
embedded fonts, and both renderers across Python 3.11.18, 3.12.10, 3.13.18,
and 3.14.10, along with sequential local validation of `satypdf.ipynb`. PDF
showcases and OOXML/Edge-rendered DOCX previews match at two pages each (and
six pages on the stress-test notebook), while interactive Microsoft Word
pagination verification for the updated DOCX layout remains pending after
headless Word COM timed out at 25 seconds. Live hosted Google Colab execution
also remains unverified in the absence of an authenticated Colab browser session.

The release requires Python 3.11 or later. Both distributions declare
`Requires-Python: >=3.11`, and pip rejects them on Python 3.10. The verified
Python 3.11–3.14 environments — plus a clean isolated production PyPI install
(`pip install --no-cache-dir satypdf==0.2.1` with offline 6-call export
checks) — use Pillow 13.x (`Pillow>=13.0.0,<14`).
[Security review](SECURITY.md)

### Shared environment & Streamlit/Pillow conflicts

Because SatyPDF requires `Pillow>=13.0.0,<14` (excluding `GHSA-78g4-xqwv-q3g8`),
installing it directly into shared or Anaconda `base` environments that hold
older Pillow pins can trigger resolver conflicts. In particular, historical
`streamlit` releases (`1.40.0`–`1.50.0`) declare `pillow<12,>=7.1.0`
(`streamlit 1.68.0` uses `pillow<14,>=9.2.0`). Install SatyPDF in a clean
virtual environment (`python -m venv .venv`) or a dedicated conda environment
and leave Anaconda `base` untouched.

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
