# Changelog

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
