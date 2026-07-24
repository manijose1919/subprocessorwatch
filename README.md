# SubProcessorWatch — Free / Community Edition · v1.0.0

[![CI](https://github.com/manijose1919/subprocessorwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/manijose1919/subprocessorwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org)

**Know the moment a vendor changes who they share your data with.**

SubProcessorWatch monitors vendor **sub-processor** and **DPA** pages and tells
you exactly what changed, so privacy and GRC teams stop manually re-checking
dozens of vendor pages every month. Under GDPR Art. 28 and SOC 2 you're
responsible for tracking your processors' sub-processors — this automates it.

This is the **open-source core** (MIT licensed). It is a complete, standalone
product: fetch, normalize, diff, store, and review vendor page changes from a
CLI and a local web dashboard.

---

## What the Free tier gives you

- ✅ Monitor up to **3 vendor pages**
- ✅ On-demand change checks (`spw check`)
- ✅ Smart diffing that ignores cosmetic markup churn (no false alarms)
- ✅ Local **SQLite** storage (WAL mode) — your data never leaves your machine
- ✅ Read-only local **web dashboard** with side-by-side diffs
- ✅ Full change history

## Free vs. Premium vs. Pro

| Capability | Free | Premium | Pro |
|---|:--:|:--:|:--:|
| Monitored vendors | 3 | 50 | ∞ |
| On-demand checks + dashboard | ✅ | ✅ | ✅ |
| Scheduled auto-checks (`watch`) | — | ✅ | ✅ |
| Email / Slack alerts | — | ✅ | ✅ |
| Structured extraction + CSV export | — | ✅ | ✅ |
| **Vendor catalog & selector templates** | — | ✅ | ✅ |
| **AI-powered change triage** (Claude) | — | — | ✅ |
| **Tamper-evident audit evidence packs** | — | — | ✅ |
| **Ed25519-signed evidence** (public-key verify) | — | — | ✅ |
| **DPA cross-border risk flags** | — | — | ✅ |
| **Auto-ticketing** (Jira/ServiceNow/GRC) | — | — | ✅ |
| **Authenticated JSON API** (multi-tenant) | — | — | ✅ |
| RBAC + retention engine | — | — | ✅ |

Premium **$79/mo** · Pro **$299/mo** (annual: $790 / $2,990). Run
`spw license issue premium` to preview tier gating locally.

---

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate         # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
pip install -e .               # installs the `spw` command

spw init
spw add "Acme" https://acme.example/subprocessors
spw check
spw serve                      # dashboard on http://127.0.0.1:8787
```

Full details in **`SETUP.md`**; day-to-day usage in **`HOW-TO.md`**.

## How it works (architecture)

```
fetch (httpx) → extract/normalize (bs4) → diff (difflib) → store (sqlite) → CLI + dashboard
                                                    │ emits events ▼
                                              plugin Registry ── paid modules subscribe
```

The core is stdlib-first (sqlite3, difflib, hashlib, http.server) with only four
light pure-Python dependencies. Paid features are isolated modules that attach
through the registry — **this build ships without them and runs fully.** (There
is a `test_public_free.py` in `tests/` that proves it.)

## License

MIT — see `LICENSE`.
