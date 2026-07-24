"""Local web dashboard (read-only).

Built on the stdlib ``http.server`` plus Jinja2 — no web framework, no ASGI
server, nothing that needs a binary wheel. All HTML generation lives in the
pure ``Renderer`` class so it is unit-testable without opening a socket; the
``serve`` function only wires ``Renderer`` to an ``HTTPServer``.

The dashboard is intentionally read-only (GET only). It never mutates state, so
it needs no CSRF protection and cannot be used to trigger fetches — mutations
happen exclusively through the CLI / scheduler.
"""

from __future__ import annotations

import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .. import __version__
from .bootstrap import AppContext
from .diff import html_diff_table

_TEMPLATES = Path(__file__).parent / "templates"
_VENDOR_RE = re.compile(r"^/vendor/(\d+)/?$")


class Renderer:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        self.env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES)),
            autoescape=select_autoescape(["html"]),
        )

    # -- shared template globals ------------------------------------------
    def _globals(self) -> dict:
        panels = []
        for panel in self.ctx.registry.dashboard_panels:
            try:
                panels.append(panel(self.ctx))
            except Exception:  # a broken Pro panel must not break the page
                continue
        return {
            "tier": self.ctx.tier.value,
            "version": __version__,
            "panels": panels,
        }

    # -- pages -------------------------------------------------------------
    def render_index(self) -> str:
        store = self.ctx.store
        vendors = store.list_vendors(active_only=False)
        name_by_id = {v.id: v.name for v in vendors}

        rows = []
        for v in vendors:
            snaps = store.list_snapshots(v.id, limit=1)
            last_changes = store.list_changes(v.id, limit=1)
            rows.append(
                {
                    "vendor": v,
                    "last_checked": snaps[0].fetched_at if snaps else None,
                    "snapshot_count": store.count_snapshots(v.id),
                    "last_change": last_changes[0] if last_changes else None,
                }
            )

        changes = [
            {
                "detected_at": c.detected_at,
                "vendor_name": name_by_id.get(c.vendor_id, "?"),
                "vendor_id": c.vendor_id,
                "change_type": c.change_type,
                "summary": c.summary,
            }
            for c in store.list_changes(None, limit=10)
        ]
        tmpl = self.env.get_template("index.html")
        return tmpl.render(vendors=rows, changes=changes, **self._globals())

    def render_vendor(self, vendor_id: int) -> Optional[str]:
        store = self.ctx.store
        vendor = store.get_vendor(vendor_id)
        if vendor is None:
            return None
        # Only the two most-recent snapshots are needed to render the diff;
        # the total is a cheap COUNT(*), not a full row load.
        snaps = store.list_snapshots(vendor_id, limit=2)
        snapshot_count = store.count_snapshots(vendor_id)
        last_changes = store.list_changes(vendor_id, limit=1)
        last_change = last_changes[0] if last_changes else None

        diff_table = None
        if len(snaps) >= 2:
            # snaps are newest-first
            diff_table = html_diff_table(snaps[1].extracted_text, snaps[0].extracted_text)

        tmpl = self.env.get_template("vendor.html")
        return tmpl.render(
            vendor=vendor,
            snapshot_count=snapshot_count,
            last_change=last_change,
            diff_table=diff_table,
            **self._globals(),
        )

    def render_changes(self) -> str:
        store = self.ctx.store
        name_by_id = {v.id: v.name for v in store.list_vendors(active_only=False)}
        changes = [
            {
                "detected_at": c.detected_at,
                "vendor_name": name_by_id.get(c.vendor_id, "?"),
                "vendor_id": c.vendor_id,
                "change_type": c.change_type,
                "summary": c.summary,
            }
            for c in store.list_changes(None, limit=200)
        ]
        tmpl = self.env.get_template("changes.html")
        return tmpl.render(changes=changes, **self._globals())


def _make_handler(renderer: Renderer):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # silence default noisy logging
            pass

        def _send(self, status: int, body: str) -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send(200, renderer.render_index())
                return
            if path in ("/changes", "/changes/"):
                self._send(200, renderer.render_changes())
                return
            m = _VENDOR_RE.match(path)
            if m:
                html = renderer.render_vendor(int(m.group(1)))
                if html is None:
                    self._send(404, "<h1>404 — vendor not found</h1>")
                else:
                    self._send(200, html)
                return
            self._send(404, "<h1>404 — not found</h1>")

    return Handler


def serve(ctx: AppContext, host: str, port: int) -> None:
    renderer = Renderer(ctx)
    httpd = HTTPServer((host, port), _make_handler(renderer))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
