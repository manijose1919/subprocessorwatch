"""``spw`` command-line interface (Typer).

The CLI is *capability-aware*: rather than paid modules injecting commands, the
core exposes stable commands (``export``, ``watch``) that consult the registry
for registered exporters/services. On the Free tier those capabilities are
absent, so the command prints a helpful upsell instead of failing obscurely.
"""

from __future__ import annotations

from typing import Optional

import typer

from .. import __version__
from .bootstrap import AppContext, build_context
from .dashboard import serve as serve_dashboard
from .licensing import LicenseError, Tier, issue_key, limits_for

app = typer.Typer(
    help="SubProcessorWatch — vendor sub-processor & DPA drift monitoring.",
    no_args_is_help=True,
    add_completion=False,
)
license_app = typer.Typer(help="License key management.", no_args_is_help=True)
app.add_typer(license_app, name="license")


def _ctx() -> AppContext:
    return build_context()


def _fmt_tier(tier: Tier) -> str:
    return tier.value.upper()


# --------------------------------------------------------------------------- #
@app.command()
def version() -> None:
    """Print the version."""
    typer.echo(f"SubProcessorWatch v{__version__}")


@app.command()
def init() -> None:
    """Initialise the local data directory and show the active tier."""
    ctx = _ctx()
    typer.echo(f"Initialised SubProcessorWatch home at: {ctx.cfg.home}")
    typer.echo(f"Active tier: {_fmt_tier(ctx.tier)}")
    if ctx.loaded_modules:
        typer.echo(f"Loaded modules: {', '.join(ctx.loaded_modules)}")
    ctx.close()


@app.command()
def status() -> None:
    """Show tier, limits, and vendor usage."""
    ctx = _ctx()
    limits = limits_for(ctx.tier)
    used = ctx.store.count_active_vendors()
    cap = limits["max_vendors"]
    cap_txt = "unlimited" if cap is None else str(cap)
    typer.echo(f"Tier:     {_fmt_tier(ctx.tier)}")
    typer.echo(f"Vendors:  {used} / {cap_txt}")
    typer.echo(f"Alerts:   {'on' if limits['alerts'] else 'off (paid)'}")
    typer.echo(f"Schedule: {'on' if limits['scheduling'] else 'off (paid)'}")
    typer.echo(f"Evidence: {'on' if limits['evidence_packs'] else 'off (Pro)'}")
    if ctx.registry.exporters:
        typer.echo(f"Exporters: {', '.join(sorted(ctx.registry.exporters))}")
    ctx.close()


@app.command()
def add(name: str, url: str) -> None:
    """Add a vendor page to monitor: spw add "Acme" https://acme.example/sub"""
    ctx = _ctx()
    try:
        vendor = ctx.service.add_vendor(name, url)
        typer.echo(f"Added vendor #{vendor.id}: {vendor.name}")
    except LicenseError as exc:
        typer.secho(str(exc), fg=typer.colors.YELLOW)
        typer.secho("→ Upgrade: spw license issue premium", fg=typer.colors.CYAN)
        raise typer.Exit(code=2)
    except ValueError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(code=1)
    finally:
        ctx.close()


@app.command(name="list")
def list_vendors() -> None:
    """List monitored vendors."""
    ctx = _ctx()
    vendors = ctx.store.list_vendors(active_only=False)
    if not vendors:
        typer.echo("No vendors yet. Add one with: spw add <name> <url>")
    for v in vendors:
        flag = "" if v.active else " (inactive)"
        typer.echo(f"#{v.id:<3} {v.name:<24} {v.url}{flag}")
    ctx.close()


@app.command()
def remove(name: str) -> None:
    """Stop monitoring a vendor (soft-deactivate; history is kept)."""
    ctx = _ctx()
    vendor = ctx.store.get_vendor_by_name(name)
    if vendor is None:
        typer.secho(f"No vendor named '{name}'", fg=typer.colors.RED)
        ctx.close()
        raise typer.Exit(code=1)
    ctx.store.set_vendor_active(vendor.id, False)
    typer.echo(f"Deactivated '{name}' (snapshots retained).")
    ctx.close()


@app.command()
def check(name: Optional[str] = typer.Argument(None, help="Vendor name; omit to check all")) -> None:
    """Fetch and diff one vendor (or all vendors)."""
    ctx = _ctx()
    try:
        if name is None:
            outcomes = ctx.service.check_all()
        else:
            vendor = ctx.store.get_vendor_by_name(name)
            if vendor is None:
                typer.secho(f"No vendor named '{name}'", fg=typer.colors.RED)
                raise typer.Exit(code=1)
            outcomes = [ctx.service.check_vendor(vendor)]
        for o in outcomes:
            marker = {
                "initial": "•",
                "modified": "⚠",
                "unchanged": " ",
            }.get(o.diff.change_type.value, " ")
            typer.echo(f"{marker} {o.vendor.name:<24} {o.diff.change_type.value:<10} {o.diff.summary}")
    finally:
        ctx.close()


@app.command()
def changes(name: Optional[str] = typer.Argument(None)) -> None:
    """Show recorded changes (optionally filtered to one vendor)."""
    ctx = _ctx()
    vendor_id = None
    if name is not None:
        vendor = ctx.store.get_vendor_by_name(name)
        if vendor is None:
            typer.secho(f"No vendor named '{name}'", fg=typer.colors.RED)
            ctx.close()
            raise typer.Exit(code=1)
        vendor_id = vendor.id
    rows = ctx.store.list_changes(vendor_id, limit=50)
    if not rows:
        typer.echo("No changes recorded.")
    for c in rows:
        typer.echo(f"[{c.detected_at}] {c.change_type:<9} vendor#{c.vendor_id}  {c.summary}")
    ctx.close()


@app.command()
def export(
    fmt: str = typer.Argument(..., help="Exporter name (e.g. csv, evidence)"),
    out: Optional[str] = typer.Option(None, "--out", "-o", help="Output file path"),
) -> None:
    """Export data using a registered exporter (paid tiers add exporters)."""
    ctx = _ctx()
    exporter = ctx.registry.exporters.get(fmt)
    if exporter is None:
        available = ", ".join(sorted(ctx.registry.exporters)) or "(none on this tier)"
        typer.secho(f"No '{fmt}' exporter on tier {_fmt_tier(ctx.tier)}.", fg=typer.colors.YELLOW)
        typer.echo(f"Available exporters: {available}")
        typer.secho("→ CSV export is Premium; evidence packs are Pro.", fg=typer.colors.CYAN)
        ctx.close()
        raise typer.Exit(code=2)
    result = exporter(ctx, out)
    typer.echo(f"Exported '{fmt}' → {result}")
    ctx.close()


@app.command()
def watch(interval: int = typer.Option(3600, help="Seconds between checks")) -> None:
    """Run scheduled monitoring (Premium+). Blocks until interrupted."""
    ctx = _ctx()
    scheduler = ctx.registry.services.get("scheduler")
    if scheduler is None:
        typer.secho(f"Scheduling is not available on tier {_fmt_tier(ctx.tier)}.", fg=typer.colors.YELLOW)
        typer.secho("→ Upgrade: spw license issue premium", fg=typer.colors.CYAN)
        ctx.close()
        raise typer.Exit(code=2)
    typer.echo(f"Watching {ctx.store.count_active_vendors()} vendor(s) every {interval}s. Ctrl+C to stop.")
    try:
        scheduler.run_forever(interval)
    except KeyboardInterrupt:
        typer.echo("\nStopped.")
    finally:
        ctx.close()


@app.command()
def serve(
    host: Optional[str] = typer.Option(None, help="Bind host"),
    port: Optional[int] = typer.Option(None, help="Bind port"),
) -> None:
    """Launch the local read-only web dashboard."""
    ctx = _ctx()
    h = host or ctx.cfg.dashboard_host
    p = port or ctx.cfg.dashboard_port
    typer.echo(f"Dashboard on http://{h}:{p}  (tier: {_fmt_tier(ctx.tier)}) — Ctrl+C to stop")
    try:
        serve_dashboard(ctx, h, p)
    finally:
        ctx.close()


@app.command()
def api(
    host: Optional[str] = typer.Option(None, help="Bind host"),
    port: int = typer.Option(8788, help="Bind port"),
) -> None:
    """Serve the authenticated read-only JSON API (Pro). Blocks until stopped."""
    ctx = _ctx()
    service = ctx.registry.services.get("api")
    if service is None:
        typer.secho(f"The JSON API is a Pro feature (tier {_fmt_tier(ctx.tier)}).", fg=typer.colors.YELLOW)
        typer.secho("→ Upgrade: spw license issue pro", fg=typer.colors.CYAN)
        ctx.close()
        raise typer.Exit(code=2)
    h = host or ctx.cfg.dashboard_host
    typer.echo(f"Pro JSON API on http://{h}:{port}  (tenant: {service.tenant}) — Ctrl+C to stop")
    if not service.expected_key:
        typer.secho("WARNING: SPW_PRO_API_KEY not set — authed endpoints will reject all requests.", fg=typer.colors.YELLOW)
    try:
        service.serve(ctx, h, port)
    finally:
        ctx.close()


# ------------------------------ license ------------------------------------ #
@license_app.command("issue")
def license_issue(tier: str = typer.Argument(..., help="free | premium | pro")) -> None:
    """Mint a demo license key for a tier."""
    try:
        t = Tier(tier.lower())
    except ValueError:
        typer.secho("tier must be one of: free, premium, pro", fg=typer.colors.RED)
        raise typer.Exit(code=1)
    key = issue_key(t)
    typer.echo(key)
    typer.secho(f"Activate with:  set SPW_LICENSE_KEY={key}", fg=typer.colors.CYAN)


@license_app.command("status")
def license_status() -> None:
    """Show the currently active tier."""
    ctx = _ctx()
    typer.echo(f"Active tier: {_fmt_tier(ctx.tier)}")
    ctx.close()


if __name__ == "__main__":
    app()
