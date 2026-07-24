# Contributing to SubProcessorWatch (Community Edition)

Thanks for your interest! This repository is the open-source **core** (MIT). The
Premium/Pro modules live in a separate commercial distribution and are out of
scope here.

## Development setup
```bash
python -m venv .venv
.venv\Scripts\activate            # source .venv/bin/activate on macOS/Linux
pip install -r requirements-dev.txt
pytest -q
```

## Ground rules
- **Tests are required.** Every behavioural change needs a test; the suite runs
  offline (httpx `MockTransport` — no live vendor pages are fetched in tests).
- **Keep the core dependency-light.** Prefer the standard library. New runtime
  dependencies need a strong justification.
- **Don't break the module boundary.** The core (`src/subprocessorwatch/core/`)
  must never import from a paid module. The product has to run with no
  `modules/` package present — `tests/test_public_free.py` enforces this.
- **Style:** match the surrounding code; `from __future__ import annotations`
  at the top of each module; keep functions small and named for intent.

## Pull requests
1. Fork and branch from `main`.
2. Ensure `pytest -q` is green (CI runs it on 3.11–3.13).
3. Update `CHANGELOG.md` under an "Unreleased" heading.
4. Open the PR with a clear description of the problem and the fix.

## Reporting issues
Include the command run, expected vs. actual behaviour, and your OS/Python
version. For security issues, please avoid public disclosure — see `SETUP.md`.
