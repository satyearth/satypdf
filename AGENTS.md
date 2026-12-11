# Development guidance

- Support Python 3.11 and later.
- Keep processing local; do not add telemetry, remote services, or implicit
  network access.
- Never execute notebook cells during export. Preserve saved cell order and all
  saved output data; report content that cannot be read instead of dropping it.
- Keep the six public calls and filename rules in `README.md`. Keep installation, platform workflows and troubleshooting in `docs/USAGE.md`. Record user-reported results separately from independent verification.
- Use only the permanent Botanical design system. Do not add a theme selector.
- Keep notebook discovery, extraction, argument parsing, design tokens, PDF
  rendering, and DOCX rendering in separate modules.
- Prefer focused pytest coverage and run `ruff check .` plus `pytest` before
  submitting changes.
- Update `docs/PROGRESS.md` when a phase or milestone changes.
- Verify DOCX layouts using read-only copies in Word. Leave application
  preferences, operating system settings, and global Git configuration untouched.
- Keep published examples synthetic or publicly licensed. Review release
  artifacts and dependency advisories before publishing.

