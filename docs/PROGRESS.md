# Progress

## Phase 1 — package foundation and saved notebook access

**Status: complete.**

- [x] Created the `src` package layout and packaging metadata.
- [x] Added project README, MIT license, `.gitignore`, and contributor guidance.
- [x] Documented the architecture, Botanical-only design direction, and
  notebook-environment limitations.
- [x] Implemented strict export argument parsing, including `.docs` normalization.
- [x] Implemented saved notebook discovery, validation, extraction, cell-order
  retention, tagged export-cell exclusion, and lossless saved-output retention.
- [x] Added automated tests for parser, discovery, and extraction behavior.
- [x] Investigated active notebook/output retrieval: no portable kernel API
  exposes unsaved frontend contents; server REST APIs are deployment-specific
  and require authenticated network access.
- [x] Run lint and automated tests: `ruff check .` passes; `pytest -q` reports
  18 passed.
- [x] Build/install the package in an isolated Python 3.12 virtual environment.
- [x] Checked dependency resolution with a pip dry run.

No live capture is implemented or claimed. PDF and DOCX renderers, including
visual output verification, are covered by Phase 2 below.

## Phase 2 — Botanical design engine

**Status: completed and verified in the production showcases.**

- [x] Added the single Botanical V2 design system with paper `#FCFAF5`, forest
  `#193E32`, sage `#EDEFE7`, terracotta `#B56B4D`, and text `#28382E`; shared
  page dimensions, margins, typography, spacing, and pagination rules.
- [x] Bundled Lora, Source Sans 3, and Source Code Pro static fonts with their
  SIL Open Font License texts and attribution.
- [x] Added shared syntax highlighting, Markdown/table presentation, saved
  output classification, image validation, and local MathText rendering.
- [x] Refined both renderers with title de-duplication, zero SatyPDF branding,
  subtle page numbers, minimal In/Out labels, monospace code, forest table
  headers, alternating rows and right-aligned numeric values.
- [x] Preserved saved cell order and placed every saved code-cell output after
  its cell without executing code.
- [x] Added a sample notebook generator and Botanical PDF/DOCX showcase.
- [x] Compared every original and revised PDF and Microsoft Word showcase page.
  Fixed Word font substitution, clipped charts and equations, short code cells
  splitting unnecessarily, and inconsistent table alignment.
- [x] Embedded Word fonts, aligned page numbering, removed generated captions,
  and preserved the original chart pixels and attachment descriptions.
- [x] Checked overflow in both renderers with long wrapped code, a 79-row
  saved table, and an 85-line traceback.
- [x] Verified `ruff check .`, `pytest -q` (40 passed), and `pip check`.
  Built both distribution formats with Hatchling, checked bundled fonts and
  licenses, and checked dependency resolution with a pip dry run.

## Phase 3 — production PDF

**Status: complete.**

- Searchable code and preserved whitespace, with embedded fonts and licensed
  glyph fallbacks. Long code wraps with continuation indentation.
- Saved output order, raster chart fidelity, local SVG, HTML and Markdown
  tables, and MathText output are covered by regression checks.
- Wide tables retain every available row and column. Repeated headers and
  complete tracebacks were checked across pages.
- The locked export calls stage complete outputs and reject an existing
  destination even if it appears during rendering. Failed exports clean up
  staging. Kernel path hints are reported explicitly.

## Phase 4 — production DOCX

**Status: complete.**

- Editable monospace code, text, and tables. Native Office Math for supported
  fractions, roots and scripts, with raster fallback for other supported TeX.
- Word layout validated with read-only copies. Application preferences were
  left unchanged.
- Visually inspected all 12 pages of the Botanical, analytics and machine
  learning showcases across PDF and Microsoft Word. Each export has two pages.
- Actual SatyArt 0.1.0 PNG and SVG exports rendered in both formats. PNG bytes
  in DOCX and chart pixels in PDF matched the original SatyArt PNG.
- Windows runtime validation passed all 54 tests in isolated environments.
  Ruff and pip check passed.
  Hatchling built both distributions,
  and a clean installation from the source distribution was verified. The
  distributions contain the bundled fonts and licenses.

## Phase 5 — platform compatibility

**Status: implemented and verified on the available Windows frontends.**

- Verified all six public export calls in Jupyter Notebook 7.6.5, JupyterLab
  4.6.6, and VS Code 1.149.0 with Jupyter 2025.9.1.
- Verified a same-directory rename with an existing JupyterLab kernel. It
  rejected unsaved outputs and exported them after a frontend save.
- Added saved-file diagnostics for hosted Colab and Kaggle kernels. Colab's
  published IPython and IPykernel pins passed the local dependency and adapter
  checks. Hosted sessions were unavailable for verification.
- Passed 63 tests in each Windows environment. Ruff and `pip check` passed.
  PDF and Word renderings matched the Phase 4 reference pixel for pixel.

Linux and macOS are unverified. Frontend-only changes and live outputs are
outside the saved-file workflow. See the [compatibility matrix](COMPATIBILITY.md)
for the tested scope.

## Phase 6 — release preparation

**Status: ready for publication with approval.** The Pillow blocker was
resolved by requiring Python 3.11 or later and `Pillow>=13.0.0,<14`.
All four supported Windows environments passed 69 tests, `pip check`
and `pip-audit`. Ruff and Twine passed. Both rebuilt distributions reject
Python 3.10, and all six public calls passed from a clean wheel installation.
[Security review](SECURITY.md)

- Restricted raster decoder choice, bounded HTML table expansion, and added
  diagnostics for malformed notebook structures. The export API, design and
  verified reference documents remain in place.
- Added synthetic notebook fixtures for the three showcases, PDF and Word
  previews, a public README and the changelog. Reused existing approved renders.
- Validated the Windows runtimes, wheel and source distribution, and installed
  wheel API. Linux, macOS and hosted notebook sessions remain unverified.
- PyPI's JSON and Simple endpoints for `satypdf` returned HTTP 404 during the
  check. Availability is provisional until upload. The configured GitHub
  repository returned HTTP 404 to an unauthenticated request.

With permission, confirm the GitHub destination, commit the reviewed files,
push the intended branch and `v0.1.0` tag, and create the GitHub release with
the changelog and validated artifacts. Recheck the PyPI name, configure
Trusted Publishing, publish those same artifacts, and verify installation
from PyPI in a clean environment.

### Final pre-publication audit

- Completed the master blueprint and audited the publication candidates,
  release distributions and local Git configuration. Removed disposable QA
  output, logs and caches. Preserved the approved showcases and test fixtures.
- Ran the complete suite and refreshed `pip-audit` for the supported reference
  runtimes. Ruff, `pip check`, and Twine passed. The saved notebook behavior and
  renderers did not change during cleanup.
- **GitHub blocked pending destination and author identity confirmation.** The
  configured remote returned HTTP 404 to an anonymous request. A repo-local
  GitHub noreply address is recommended if the author email should stay private.
- **PyPI artifacts ready.** The public name lookup returned HTTP 404. PyPI
  determines name availability at publication, which still needs approval.

## Phase 7 — v0.2.0 layout optimization, Colab tutorial & release preparation

**Status: complete; validated across Python 3.11–3.14, ready for private GitHub v0.2.0 release.**

- [x] Refined Botanical V2 typographic hierarchy (`30pt` title, `20/15.5/12pt`
  headings with stronger above-heading breathing room), harmonized `10.0pt`
  inline code in both engines, and improved small-text contrast (`#57645A` muted,
  `#92513A` inline code).
- [x] Implemented proportional content-weighted table column widths (`table_column_widths`),
  column-consistent header alignment (`table_column_alignments`), Markdown table
  column alignments (`:---`, `:---:`, `---:`), and fixed OOXML `tblGrid`/`tblLayout`
  widths in DOCX.
- [x] Added nested bullet/ordered Markdown list support (`indent` levels) and
  aligned blockquote terracotta border offsets between PDF and DOCX.
- [x] Improved pagination and long-output splitting: `KeepHeadingWithStart` splits
  medium/long tables on partial pages, PDF `_text_panel` uses `LongTable` per line
  with `wordWrap="CJK"` and split row padding, and DOCX output panels split into
  per-line paragraphs while preserving `cell.text`.
- [x] Visually verified all pages of the three regenerated showcases (2 pages each
  in PDF and local OOXML/Edge DOCX render) and a 6-page complex stress-test
  notebook; fixed DOCX code line-spacing (`AT_LEAST` rather than exact) and
  tightened `keep_with_next` / vertical rhythm for 2-page showcase parity.
- [x] Regenerated `examples/botanical-showcase.pdf-preview.png` (`993x1403`) and
  `examples/botanical-showcase.docx-preview.png` (`992x1404`, via local OOXML/Edge
  rendering because headless Word COM timed out at 25s).
- [x] Added the beginner-friendly Google Colab tutorial notebook (`satypdf.ipynb`),
  validating all six `satypdf.export()` demonstrations without filename collisions
  and verifying export of the tutorial notebook itself.
- [x] Upgraded package version to `0.2.0`, built reproducible wheel and sdist
  artifacts (`twine check` passed) alongside preserved `v0.1.0` artifacts, and
  verified `73 passed` tests, `pip check`, offline six-call API execution, and
  `pip-audit 2.10.1` (`No known vulnerabilities found`) across Python 3.11.18,
  3.12.10, 3.13.18, and 3.14.10. Interactive native Word pagination confirmation,
  Linux/macOS, hosted Colab/Kaggle verification, and PyPI publication remain open.

## Phase 8 — Public v0.2.1 GitHub & PyPI release, verification, and cleanup

**Status: complete; `v0.2.1` published on GitHub and production PyPI and verified post-release.**

- [x] Audited remote GitHub visibility (`https://github.com/satyearth/satypdf`
  verified public via HTTP 200) and preserved existing `v0.1.0` and `v0.2.0`
  Git tags, GitHub releases, and local `dist/` archives.
- [x] Finalized `README.md` with live PyPI badge, GitHub `v0.2.1` release badge,
  Open in Colab button, absolute repository URLs, preview images, all six
  `satypdf.export()` variants, troubleshooting, and isolated-environment
  guidance explaining the `Pillow>=13.0.0,<14` vs. older `streamlit`
  (`1.40.0`–`1.50.0` `pillow<12,>=7.1.0`) / Anaconda `base` conflict.
- [x] Finalized `satypdf.ipynb` into a minimal installation-and-usage tutorial
  using `%pip install satypdf`, Python `>= 3.11` verification, real sample
  table/Matplotlib/equation outputs, non-destructive `tempfile.mkdtemp` folders
  restoring `cwd` and `SATYPDF_NOTEBOOK_PATH`, resolved `.resolve()` download
  paths, and repeatable local + self-export validation (hosted Colab/Kaggle,
  Linux/macOS, and interactive native Word pagination remain unverified).
- [x] Created GitHub Release `v0.2.1` (`SatyPDF v0.2.1 — Documentation & Public
  Release`), verified production PyPI `satypdf 0.2.1` JSON/Simple/hash parity
  (`cdfb12647111f0d54e0d9300065a00e524282fb9aa9d84f37f58d5a2d1de9276` wheel and
  `6d079b7ca10a09d89c82a1cb6c34912fa1a45881e1cada59bad638467b84b65f` sdist),
  verified clean isolated `pip install satypdf==0.2.1` with offline six-call
  execution and source preservation, and removed the unused Trusted Publishing
  workflow (`.github/workflows/publish-pypi.yml`) and `pypi` GitHub environment.
- [x] Verified `pytest` (`73 passed`), `ruff`, `pip check`, strict Twine checks,
  multi-runtime clean wheel + `pip-audit` checks across Python 3.11.18–3.14.10,
  and final workspace security/metadata and clean repository state scans.

## Phase 9 — v0.2.2 documentation release

**Status: complete.** The documentation-only release is available on
[GitHub](https://github.com/satyearth/satypdf/releases/tag/v0.2.2) and was
manually published to [PyPI](https://pypi.org/project/satypdf/0.2.2/) on
2026-12-10.

- Verified live PyPI metadata and the rendered README, including all six
  export examples, the Colab button, and both document previews.
- Checked the JSON and Simple index records and independently downloaded both
  distributions from PyPI and GitHub. Their SHA-256 digests match the local
  release archives and the approved hashes in the GitHub release notes.
- Installed the published wheel in an isolated Windows Python 3.12.10
  environment. `pip check` and all six offline export calls passed, including
  filename collision protection and saved notebook preservation.

## Phase 10 — v0.2.3 release candidate

- Reproduced false unsaved errors in Jupyter Notebook and JupyterLab when
  users saved edited code alongside its last output. Verified the saved-edit
  fix, genuine unsaved-output rejection, and same-directory rename recovery
  in real local frontends.
- Reproduced the same v0.2.2 error in VS Code. Candidate unit coverage
  passed with VS Code metadata. The live candidate rerun could not finish
  connecting its isolated kernel.
- Removed the mandatory IPython dependency and tested the no-hard-link
  publication fallback with concurrent writers and injected interruptions.
- Added regressions for currency, identifiers, nested formatting, progress
  output, MIME alternatives, export-only cells, and searchable PDF glyphs.
  Inspected PDF renders and a read-only Word copy of the synthetic fixture.
- Verified isolated Windows wheels on Python 3.11–3.14, including upgrades
  from 0.2.1 and 0.2.2. See [compatibility](COMPATIBILITY.md) for the
  remaining platform and font limits.
- Prepared an unpublished `0.2.3rc1` for real-user testing. The final release
  and tag await approval.

### RC2 saved-notebook reliability

- A Windows Jupyter Notebook user reported a running-cell mismatch in RC1.
  Reproduced it in notebooks created in Jupyter Notebook and JupyterLab.
  The active and saved cell IDs matched. The running destination differed
  from the last saved source.
- Reproduced the exact error in VS Code Jupyter and verified RC2 with the
  installed wheel and a local loopback Jupyter kernel. VS Code's active cell
  URI identified the saved file independently of its stored cell ID.
- RC2 reads the identified disk snapshot and reports freshness as a warning.
  Both frontends exported from newly added and edited export cells. Covered
  conflicting identities, unreadable saves, recovery after rename, and
  source preservation with regressions.
- Verified reorder, deletion, restart, and repeated exports in newly created
  Jupyter Notebook and JupyterLab notebooks. All six export variants passed
  in both frontends with concurrent notebooks. Ruff, 100 tests, and
  `pip check` passed on Windows Python 3.12.10.
- Verified numeric inline math, Markdown references, nested image
  attachments, and zero-based list numbering in generated PDF and DOCX.
  Inspected the PDF and a read-only copy rendered by Word.
- Rechecked Windows font fallback and tested explicit PDF failures for
  unsupported scripts, with the original text preserved in DOCX. Fixed
  cleanup when interruption occurs at the start of exclusive publication.
- Prepared `0.2.3rc2` for real-user testing. Publication remains pending.

### RC3 production audit

- Continued from RC2 commit `378fb39`. A bare notebook export displays one result. Assigning the returned path keeps the cell quiet. Explicit-source conflicts and observed changes to saved execution counts issue warnings.
- JupyterLab 4.6.7 and Notebook 7.6.6 on Windows passed all six variants with concurrent kernels. The browser retrieved the exact document bytes from each link. Saved edits, output freshness and rename recovery passed.
- VS Code Jupyter 2025.9.1 exported both formats with the installed RC3 wheel and a local Python 3.12.14 kernel. Each export displayed one rich status. Both documents contained the active notebook's saved content with another notebook in the same directory. The source retained its original empty outputs.
- The local suite passed 104 tests. A separate synthetic fixture preserved real Pandas Styler and MultiIndex data, NumPy arrays, Rich and tqdm streams, and a static Plotly chart in both formats.
- Colab and Kaggle selection use the current runtime. Adapter tests passed locally. The browser host did not expose an authenticated hosted session. JupyterLite and complex-script PDF shaping remain unsupported.
- Existing release artifacts are retained. Final publication awaits real-user approval.

- All 12 GitHub Actions combinations passed. Fresh Windows wheel installs and upgrades from RC2 passed offline exports and dependency checks, including dedicated conda. Visually inspected the synthetic PDF page and the corresponding native page image from a read-only Word copy.
- Built twice from separate tracked-source trees with Hatchling 1.33.0 and SOURCE_DATE_EPOCH=1580601600. Strict Twine validation, archive member comparisons and wheel RECORD verification passed.

## First stable release (v1.0.0)

Version 1.0.0 descends from RC3 at fb139f2, including the RC1 and RC2 fixes. The user reported successful PDF and DOCX exports in all five notebook frontends. Independent local frontend, adapter and cross-platform evidence is recorded in COMPATIBILITY.md. The stable release shortens the freshness warning and Colab picker prompt and adds the beginner-friendly installation and usage guide. PR #1 merged into `main`, obsolete branches were deleted, local `dist/` retains only `1.0.0` artifacts, GitHub release `v1.0.0` was synchronized with `main` (`b218968`), and `satypdf 1.0.0` was published to [PyPI](https://pypi.org/project/satypdf/1.0.0/) and verified post-publication (metadata, `Documentation` URL, SHA-256 parity with GitHub `v1.0.0`, clean isolated `pip install satypdf==1.0.0`, `pip check`, and offline six-variant export with source preservation).

Stable validation passed 106 local tests, Ruff, all 12 OS/Python matrix jobs, upgrades from published 0.2.1 and 0.2.2, pip check and the third-party dependency audit. All six wheel calls preserved saved contents offline and refused collisions. Visually reviewed the PDF and a read-only Microsoft Word rendering. Two tracked-source builds matched byte for byte and passed strict Twine and archive checks. [Validation run](https://github.com/satyearth/satypdf/actions/runs/48785124569)
