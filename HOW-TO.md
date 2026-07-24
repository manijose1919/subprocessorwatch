# HOW-TO — SubProcessorWatch (Free Edition)

A task-oriented guide to daily use.

## Add a vendor to monitor
```bash
spw add "Acme Corp" https://acme.example/subprocessors
```
Free tier allows **3** vendors. A 4th prompts you to upgrade.

## List / remove vendors
```bash
spw list
spw remove "Acme Corp"      # soft-deactivate; history is retained
```

## Check for changes
```bash
spw check "Acme Corp"       # one vendor
spw check                   # all vendors
```
Each result shows one of:
- `initial` — first capture (baseline)
- `unchanged` — no difference from last time
- `modified` ⚠ — the page content changed

## Review what changed
```bash
spw changes                 # recent changes, all vendors
spw changes "Acme Corp"     # one vendor's history
```
For a visual, side-by-side diff, use the dashboard:
```bash
spw serve
```
Then open **http://127.0.0.1:8787** and click a vendor.

## A typical monthly workflow
1. `spw check` — refresh every vendor.
2. Open the dashboard, review any `modified` badges.
3. For each real change (e.g. a new sub-processor), assess whether your DPA and
   records of processing need updating.

## Check your tier and usage
```bash
spw status
```

## Preview the paid tiers
```bash
spw license issue premium   # prints a demo license key
set SPW_LICENSE_KEY=SPW-PREMIUM-...   # (export on macOS/Linux)
spw status                  # now shows PREMIUM limits
```
> The Free build ships **without** the premium/pro modules, so activating a key
> raises the limits but the paid *features* (alerts, scheduling, CSV, evidence)
> require the commercial build. Contact **sales@subprocessorwatch.example**.

## Command reference
| Command | Purpose | Tier |
|---|---|---|
| `spw init` | Initialize the data directory | Free |
| `spw add <name> <url>` | Start monitoring a vendor | Free |
| `spw list` | List vendors | Free |
| `spw remove <name>` | Deactivate a vendor | Free |
| `spw check [name]` | Fetch & diff one/all vendors | Free |
| `spw changes [name]` | Show recorded changes | Free |
| `spw serve` | Launch the local dashboard | Free |
| `spw status` | Show tier, limits, usage | Free |
| `spw license issue <tier>` | Mint a demo license key | Free |
| `spw watch` | Scheduled monitoring | Premium |
| `spw export <fmt>` | Export (`csv`, `triage`, `evidence`) | Premium/Pro |
| `spw api` | Serve the authenticated JSON API | Pro |

> The paid commands appear in this build but respond with an upgrade prompt —
> their features live in the commercial distribution. Contact
> **sales@subprocessorwatch.example**.
