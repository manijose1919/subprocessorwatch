# Changelog

All notable changes to SubProcessorWatch (Free / Community Edition) are
documented here. This project adheres to [Semantic Versioning](https://semver.org).

## [1.0.0] — 2026-07-24

First stable release of the open-source core.

### Added
- Vendor sub-processor / DPA page monitoring: fetch → normalize → diff → store.
- Smart, markup-noise-resistant diffing (cosmetic churn never triggers alerts).
- Local SQLite storage in WAL mode (safe concurrent read while a writer runs).
- `spw` CLI: `init`, `add`, `list`, `remove`, `check`, `changes`, `serve`,
  `status`, `license issue/status`.
- Read-only local web dashboard (`spw serve`) with side-by-side diffs.
- HMAC-signed license-key tier system (Free / Premium / Pro) with a plugin
  registry; the core runs fully standalone with no paid modules present.

### Security
- 5 MB per-page fetch ceiling (DoS protection).
- Thread-safe storage; dashboard is read-only and binds to localhost by default.

[1.0.0]: https://github.com/manijose1919/subprocessorwatch/releases/tag/v1.0.0
