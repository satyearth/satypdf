# Changelog

## 1.0.0 — First stable release candidate

- Export saved notebooks to Botanical PDF and DOCX with all six existing calls. Keep the returned path, avoid overwriting documents, and display a single success result in notebook views.
- Preserve saved edits and reject conflicting notebook identities. Explain execution-count differences briefly. Colab and Kaggle select saved copies explicitly and use writable destinations.
- Preserve reference links, nested attachments, zero-based lists, currency, identifiers and saved terminal updates. Report unavailable representations and unsupported PDF shaping.
- Retain interrupted-write cleanup, snapshot checks, the patched Pillow requirement and optional use of the frontend’s existing IPython shell.
- Real users reported both formats working across all five notebook frontends. See the compatibility guide for independent evidence.

## 0.2.3rc3

- Display one notebook export result with its absolute path and a relative link in supported Jupyter views. Report observed freshness and identity differences.
- Add explicit saved-file selection in Colab and interactive Kaggle with writable default destinations.
- Reject duplicate JSON keys and inconsistent reads. Report unsupported right-to-left PDF layout and Indic shaping. Try known system faces on Linux and macOS.
- Add GitHub Actions tests for Python 3.11–3.14.

## 0.2.3rc2

- Use the editor or kernel's saved notebook path without checking execution
  history or matching the running export source. Warn about saved-state
  limits and reject conflicting notebook identities.
- Restore inline equations such as dollar-delimited `2 x` and `2 x + 1`.
  Preserve reference-link destinations, nested attachments and ordered lists
  that start at zero.
- Clean up the exclusively created destination when the initial ownership
  check is interrupted.

## 0.2.3rc1

- Recognize saved source edits with an already recorded execution, and
  recheck the same notebook during a concurrent frontend save.
- Use the frontend's loaded shell when present. Standalone and explicit-path
  exports no longer need IPython.
- Support exclusive destination writes on filesystems without hard links.
- Preserve currency, identifiers, nested inline formatting, and saved
  terminal updates. Exclude cells dedicated to exporting and displaying the
  output path. Warn when using an alternate saved representation.
- Improve searchable PDF text for common emoji and CJK text with Windows
  fallback fonts. Add bounded notebook, image, SVG, and equation input checks.

## 0.2.2

- Streamline the README around the six export variants, PDF and DOCX previews,
  and showcase links.
- Simplify the notebook guide with install, export, and explicit saved-file
  selection and download steps for Colab. Hosted Colab remains unverified.
- Verify the manual [PyPI publication](https://pypi.org/project/satypdf/0.2.2/),
  including the rendered README, artifact hashes, and all six export variants
  from an isolated installation.

## 0.2.1

- Verify live production PyPI publication of `satypdf 0.2.1`
  (`https://pypi.org/project/satypdf/`, matching GitHub Release `v0.2.1`
  SHA-256 digests, clean `pip install satypdf==0.2.1`, and offline six-API
  verification).
- Remove unused Trusted Publishing workflow configuration
  (`.github/workflows/publish-pypi.yml` and GitHub `pypi` environment).
- Add live PyPI badge and document the `Pillow>=13.0.0,<14` vs. older
  `streamlit` (`1.40.0`–`1.50.0` `pillow<12,>=7.1.0`) dependency conflict in
  shared/Anaconda `base` environments, recommending isolated environments; trim
  `satypdf.ipynb` to a minimal installation-and-usage guide.

- Refine `README.md` for public GitHub (`v0.2.1`) and PyPI distribution:
  use `pip install satypdf` (PyPI availability begins with `v0.2.1`) alongside
  verified GitHub Releases (`v0.2.1`) and source instructions, use absolute
  GitHub URLs and preview images, clarify sibling vs. working-directory
  destination paths, document Python `>=3.11`, all six `satypdf.export()`
  variants, collision prevention, and `UnsupportedFormatError`.
- Finalize `satypdf.ipynb` for Google Colab and local runs: use `%pip install satypdf`,
  replace destructive `shutil.rmtree` cleanup with unique temporary workspaces,
  preserve caller working directory and `SATYPDF_NOTEBOOK_PATH`, resolve absolute
  output paths before downloads, add real Matplotlib/HTML DataFrame/math outputs,
  document all six API variants without collisions, and clean Ruff lint issues.
- Reconcile documentation (`docs/BLUEPRINT.md`, `docs/COMPATIBILITY.md`,
  `docs/SECURITY.md`, `docs/PROGRESS.md`) with the public `v0.2.1` release and
  preserve `v0.1.0` and `v0.2.0` artifacts.

## 0.2.0

- Improve document structure, vertical rhythm, and Botanical V2 small-text
  contrast (`#57645A` muted labels/captions and `#92513A` inline code at a
  consistent `10.0pt` across PDF and DOCX).
- Add proportional content-weighted table column widths, column-consistent
  header alignment for numeric columns, Markdown column alignments
  (`:---`, `:---:`, `---:`), and fixed OOXML `tblGrid`/`tblLayout` widths.
- Support nested bullet and ordered Markdown lists and align blockquote border
  offsets across PDF and DOCX.
- Improve pagination and long-output splitting: allow partial-page splitting of
  headings with splittable tables/code, paginate multi-line PDF text/traceback
  panels via `LongTable` with `wordWrap="CJK"`, split DOCX output panels into
  per-line paragraphs while preserving `cell.text`, use `AT_LEAST` line spacing
  for DOCX code lines, and refine `keep_with_next` / `KeepTogether` thresholds.
- Add the beginner-friendly Google Colab tutorial notebook (`satypdf.ipynb`)
  covering wheel installation, all six `satypdf.export()` variants, saved
  notebook workflows, and platform limitations.
- Regenerate PDF and DOCX showcases and preview PNGs (`botanical-showcase.docx-preview.png`
  rendered via local OOXML and headless Edge; native Microsoft Word interactive
  pagination confirmation remains pending).

## 0.1.0 (unreleased)

- Export saved Python notebooks to PDF and editable DOCX using Botanical V2.
- Preserve cell order and saved outputs, including static SatyArt charts,
  wide tables, complete tracebacks, and supported equations.
- Detect the saved notebook in supported local Jupyter and VS Code sessions,
  exclude standalone export cells, and protect existing destinations.
- Require the declared raster format, reject oversized HTML table grids, and
  report malformed notebook files consistently.
- Require Python 3.11 or later and Pillow 13.0.0 or later within the 13.x
  series to include the image decoder security fixes.
- Include synthetic notebook fixtures, their approved exports, and the
  compatibility and security reviews.
