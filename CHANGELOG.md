# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `--share` omits report time, raw DxDiag notes, and individual details from
  other Windows problem reports in all output formats.

### Fixed

- Reports with incomplete disk measurements render without crashing. DxDigest
  reports missing Windows drive data instead of marking it healthy.

## [0.1.0] - 2026-12-15

### Added

- `dxdigest` reads a DxDiag text report (UTF-16, UTF-8 or Windows-1252) or,
  on Windows with no file, runs DxDiag and reads its report.
- Checks for a missing graphics driver, device problem codes, DxDiag's own
  notes, graphics driver resets and other problem reports, displays below
  their preferred refresh rate, old graphics drivers, memory and drive space.
- A summary of Windows, processor, memory, graphics, displays and drives that
  never includes the machine name or Machine Id.
- Text, Markdown and JSON output, `--problems-only` and `--fail-on`.

[Unreleased]: https://github.com/LathanTweaks/dxdigest/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/LathanTweaks/dxdigest/releases/tag/v0.1.0
