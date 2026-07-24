# SETUP — SubProcessorWatch (Free Edition)

## Requirements
- Python **3.11+** (tested on 3.14)
- No compiler / native toolchain needed — all dependencies are pure-Python
  (one has a prebuilt wheel). Works on Windows, macOS, Linux.

## 1. Create an isolated environment
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate
```

## 2. Install
```bash
pip install -r requirements.txt
pip install -e .          # exposes the `spw` command via pyproject scripts
```

## 3. Initialize
```bash
spw init
```
This creates the data directory (default `~/.subprocessorwatch/`, holding
`spw.db` and snapshots) and prints the active tier (`FREE`).

## 4. Configuration (optional)
All settings have sane defaults. To override, copy the example config:
```bash
# Windows
copy config\spw.example.toml %USERPROFILE%\.subprocessorwatch\spw.toml
# macOS / Linux
cp config/spw.example.toml ~/.subprocessorwatch/spw.toml
```

| Setting | Env var | Default |
|---|---|---|
| Data directory | `SPW_HOME` | `~/.subprocessorwatch` |
| Dashboard host | `SPW_DASHBOARD_HOST` | `127.0.0.1` |
| Dashboard port | `SPW_DASHBOARD_PORT` | `8787` |
| Request timeout (s) | `SPW_REQUEST_TIMEOUT` | `20` |
| Max page size (bytes) | `SPW_MAX_CONTENT_BYTES` | `5000000` |

Environment variables always win over the config file.

## 5. Verify the install (run the tests)
```bash
pip install -r requirements-dev.txt
pytest -q
```
You should see all tests pass, including `test_public_free.py`, which proves the
product runs with no paid modules present.

## Uninstall / reset
Delete the data directory (`SPW_HOME`) to wipe all monitored vendors and
history. Nothing is written outside it.

## Troubleshooting
- **`spw: command not found`** — ensure the venv is activated and you ran
  `pip install -e .`. Alternatively run `python -m subprocessorwatch.core.cli`.
- **Dashboard won't load** — confirm nothing else is on port 8787, or run
  `spw serve --port 9000`.
- **A page shows "too large"** — raise `SPW_MAX_CONTENT_BYTES` for that vendor.
