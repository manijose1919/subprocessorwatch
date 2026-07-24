# Roadmap

## v1.0.0 — shipped (2026-07-24)
Stable open-source core: monitoring, diffing, CLI, dashboard, tiered plugin
architecture. See `CHANGELOG.md`.

## v1.1 — planned (core / community)
- **Per-vendor selector field** — store an optional CSS selector on a vendor so
  the check pipeline extracts only the relevant page region (reduces noise).
  *(Requires a small vendor-schema migration in core.)*
- **JSON export in the Free tier** — `spw export json` for the change log
  (CSV stays Premium).
- **Vendor tags & filtering** — group vendors (e.g. by data category) in the CLI
  and dashboard.
- **`spw check --fail-on-change`** — non-zero exit on drift, for use in CI/cron.
- **Dashboard: history timeline** per vendor (all snapshots, not just latest diff).

## Beyond v1.1 (commercial edition)
Premium/Pro enhancements — hosted multi-tenant SaaS, richer AI triage models,
asymmetric evidence key rotation, more first-class integrations — are tracked in
the private commercial repository.

Contributions welcome — see `CONTRIBUTING.md`.
