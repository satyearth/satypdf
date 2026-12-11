# Release security review

## First stable candidate

Version 1.0.0 retains RC3’s local processing, explicit hosted file selection, bounded reads, static rendering and exclusive publication. The generated files contain the notebook content the user selects. Review saved text and image metadata before sharing a document. Existing releases and candidate distributions are retained under dist/history with SHA-256 checksums.

## Historical dependency findings

SatyPDF uses Pillow to parse saved images. PyPI's advisory records for Pillow
12.3.0 list 13.0.0 as the fixed release. Pillow 13.0.0 requires Python 3.11
or later and provides Windows wheels for Python 3.11–3.14. SatyPDF 0.1.0
therefore requires Python 3.11 or later and `Pillow>=13.0.0,<14`.
[Pillow 12.3.0 advisory data](https://pypi.org/pypi/pillow/12.3.0/json)
[Pillow 13.0.0 release metadata](https://pypi.org/project/pillow/13.0.0/)
[Pillow maintainer advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-78g4-xqwv-q3g8)

Python 3.11–3.14 resolved Pillow 13.0.0. The final advisory scans for those
four Windows environments reported zero known vulnerabilities. The
workspace development environment was refreshed to the release constraints
and also passed a fresh audit. The historical minimum
IPython version excluded a Colab pin affected by `PYSEC-2023-17`. The development extra also excludes the affected
pytest releases identified in the initial scan. Advisory scans cover the
resolved Python distributions against their published records. They cannot
establish the safety of arbitrary notebook inputs or native code bundled by
transitive dependencies.
[IPython advisory](https://osv.dev/vulnerability/PYSEC-2023-17)

SatyPDF 0.2.3rc1 removes IPython from its install requirements. It reads
metadata from an already loaded shell and neither installs an older shell
nor imports one during standalone export. The Pillow security floor stays
at `13.0.0`. Fresh and upgrade candidate environments on Windows Python
3.11–3.14 passed `pip check` and `pip-audit` for their resolved packages.

## Notebook and output handling

- Export reads a saved local notebook and never executes its cells. HTML is
  parsed as static text and tables. Embedded media and scripts in HTML are
  rejected. SVG uses hardened XML parsing, rejects external resources and
  executable content, and renders without resolving resources on the network.
- Saved raster payloads open only with the decoder declared by their MIME type.
  This prevents a mislabeled file from invoking another Pillow plugin. HTML
  table expansion is bounded before building the presentation grid.
- Destinations are local, use staged writes, and refuse to replace an existing
  file. The public API can intentionally write to a user-selected local path.
- Where hard links are unavailable, exclusive creation prevents overwrite.
  A recoverable write failure or keyboard interrupt removes the incomplete
  destination. A force-kill or power loss can leave a partial file.
- RC2 also cleans up when a keyboard interrupt arrives during the initial
  file-ownership check. Cleanup only unlinks a path that still identifies the
  exclusively created file.
- Input checks bound notebook size to 256 MiB and put limits on encoded images,
  raster pixels, SVG source, table grids, and equations. MIME fallback uses
  another stored representation and reports the substitution. An unreadable
  image cannot silently become a plain-text chart description.
- Output reproduces authored content. Original raster payloads can retain
  embedded metadata. Review private notebook content and original assets
  before sharing an exported document.

## Release contents

The pre-publication audit inventoried tracked, untracked, hidden and ignored
paths. It inspected the GitHub candidates, wheel and source distribution,
including notebook outputs and metadata, raster metadata, PDF text and
metadata, and Word XML and relationships. It found no credential patterns or
personal paths in the intended publication files. The six showcase documents
contained no promotional branding, PDF actions or annotations, Word macros, or
external Word relationships. The MIT attribution and font copyright notices
are intentional.

A refreshed audit for the `0.2.1` release rescanned all candidate
source, test, documentation, fixture, `README.md`, `satypdf.ipynb`, showcase,
and preview files (`src/`, `tests/`, `docs/`, `examples/`, root files),
confirming zero secrets, zero machine-specific paths, zero external Word
relationships or macros, zero PDF annotations/links, and zero known
vulnerabilities from `pip-audit` across isolated Python 3.11.18, 3.12.10,
3.13.18, and 3.14.10 environments as well as `pyproject.toml` dependencies.
Post-publication checks also confirmed matching SHA-256 digests between PyPI
`0.2.1` distributions and GitHub Release `v0.2.1` artifacts, verified a clean
isolated `pip install satypdf==0.2.1` with offline export checks, and removed
the unused Trusted Publishing workflow and `pypi` GitHub environment.

Disposable local QA captures, logs and isolated frontend profiles contained
machine-specific paths or session state. They were excluded from publication
and removed during cleanup. The ignore rules exclude private notebooks, local
configuration and common credential files. The built `dist/` archives are kept
locally and excluded from Git.

Repository-local Git identity is configured with the GitHub noreply email
(`76532016+satyearth@users.noreply.github.com`). The remote repository
(`https://github.com/satyearth/satypdf`) is public with no embedded credentials.
Only reviewed branches, tags, and validated release assets are published.

## VS Code shared-state probe

An early Phase 5 verification opened VS Code's default shared-state store.
Logs confirm the store was opened. They do not establish whether entries were
written or changed. Subsequent verification redirected shared storage into a
disposable workspace profile. Phase 6 did not inspect, modify, or delete
application data to resolve that uncertainty.

## RC3 review

The Colab picker writes to a temporary file with a package-chosen name. Kaggle requires explicit selection. Both use only the current runtime. Status links use escaped text and percent-encoded relative paths under the notebook directory. Reads reject duplicate JSON keys and check file length and modification time. These checks depend on the filesystem exposing concurrent changes. Existing documents retain exclusive publication protection.

The Windows 3.11 test interpreter initially supplied setuptools 79.0.1. Updating that isolated environment to 84.2.1 cleared its advisory findings. Audits of resolved third-party packages then passed for all four wheel environments. A saved notebook can retain the absolute output path shown by the display hook. Clear that cell output before sharing if the directory name is private.
