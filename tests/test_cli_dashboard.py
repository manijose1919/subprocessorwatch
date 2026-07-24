"""Layer 4 tests — CLI commands and dashboard rendering (offline)."""

from __future__ import annotations

import httpx
import pytest
from typer.testing import CliRunner

from subprocessorwatch.core.bootstrap import build_context
from subprocessorwatch.core.cli import app
from subprocessorwatch.core.dashboard import Renderer
from subprocessorwatch.core.models import Snapshot
from subprocessorwatch.core.service import MonitorService

runner = CliRunner()


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SPW_HOME", str(tmp_path))
    monkeypatch.delenv("SPW_LICENSE_KEY", raising=False)
    return tmp_path


# -------------------------------- CLI --------------------------------------
def test_cli_add_and_list(home) -> None:
    r = runner.invoke(app, ["add", "Acme", "https://acme.example/sub"])
    assert r.exit_code == 0, r.output
    assert "Added vendor" in r.output

    r = runner.invoke(app, ["list"])
    assert "Acme" in r.output


def test_cli_status_shows_free_tier(home) -> None:
    r = runner.invoke(app, ["status"])
    assert r.exit_code == 0
    assert "FREE" in r.output
    assert "3" in r.output  # free vendor cap


def test_cli_free_limit_blocks_fourth_vendor(home) -> None:
    for i in range(3):
        assert runner.invoke(app, ["add", f"V{i}", f"https://v{i}.example"]).exit_code == 0
    r = runner.invoke(app, ["add", "V4", "https://v4.example"])
    assert r.exit_code == 2
    assert "Upgrade" in r.output


def test_cli_export_upsell_on_free(home) -> None:
    r = runner.invoke(app, ["export", "csv"])
    assert r.exit_code == 2
    assert "Premium" in r.output


def test_cli_watch_upsell_on_free(home) -> None:
    r = runner.invoke(app, ["watch"])
    assert r.exit_code == 2
    assert "Upgrade" in r.output


def test_cli_license_issue_roundtrip(home) -> None:
    r = runner.invoke(app, ["license", "issue", "pro"])
    assert r.exit_code == 0
    assert r.output.strip().splitlines()[0].startswith("SPW-PRO-")


# ----------------------------- dashboard -----------------------------------
def test_dashboard_index_lists_vendor(home) -> None:
    ctx = build_context()
    ctx.service.add_vendor("Acme", "https://acme.example/sub")
    html = Renderer(ctx).render_index()
    assert "Acme" in html
    assert "SubProcessorWatch" in html
    ctx.close()


def test_dashboard_vendor_detail_and_diff(home) -> None:
    ctx = build_context()
    vendor = ctx.service.add_vendor("Acme", "https://acme.example/sub")

    client = _two_state_client()
    ctx.service.check_vendor(vendor, client=client)   # initial
    ctx.service.check_vendor(vendor, client=client)   # modified
    client.close()

    html = Renderer(ctx).render_vendor(vendor.id)
    assert html is not None
    assert "Acme" in html
    assert "table" in html.lower()  # diff table present
    assert Renderer(ctx).render_vendor(999999) is None
    ctx.close()


def _two_state_client() -> httpx.Client:
    states = [
        "<body><p>AWS</p><p>GCP</p></body>",
        "<body><p>AWS</p><p>GCP</p><p>Azure</p></body>",
    ]
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        idx = min(calls["n"], len(states) - 1)
        calls["n"] += 1
        return httpx.Response(200, html=states[idx])

    return httpx.Client(transport=httpx.MockTransport(handler))
