"""Layer 2 tests — fetch (offline via MockTransport) & extract."""

from __future__ import annotations

import httpx
import pytest

from subprocessorwatch.core.config import load_config
from subprocessorwatch.core.extract import compute_hash, extract_and_hash, extract_text
from subprocessorwatch.core.fetch import FetchError, fetch_url


@pytest.fixture()
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("SPW_HOME", str(tmp_path))
    return load_config()


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_success(cfg) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "acme.example"
        return httpx.Response(200, html="<html><body>Sub-processors: AWS</body></html>")

    res = fetch_url("https://acme.example/sub", cfg, client=_client(handler))
    assert res.status == 200
    assert "AWS" in res.html


def test_fetch_returns_error_status_without_raising(cfg) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="not found")

    res = fetch_url("https://acme.example/gone", cfg, client=_client(handler))
    assert res.status == 404  # surfaced, not raised


def test_fetch_transport_failure_raises(cfg) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns boom")

    with pytest.raises(FetchError):
        fetch_url("https://nope.example", cfg, client=_client(handler))


def test_fetch_rejects_oversized_body(cfg) -> None:
    cfg.max_content_bytes = 100  # tiny ceiling for the test

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="x" * 5000)

    with pytest.raises(FetchError, match="too large"):
        fetch_url("https://big.example", cfg, client=_client(handler))


def test_extract_strips_scripts_and_styles() -> None:
    html = """
        <html><head><style>.x{color:red}</style></head>
        <body>
          <script>var csrf='abc123';</script>
          <h2>Sub-processors</h2>
          <ul><li>Amazon Web Services</li><li>Google Cloud</li></ul>
        </body></html>
    """
    text = extract_text(html)
    assert "csrf" not in text
    assert "color:red" not in text
    assert "Amazon Web Services" in text
    assert "Google Cloud" in text


def test_extract_is_stable_against_irrelevant_markup() -> None:
    # Same visible content, different nonce/script => identical hash.
    a = "<body><script>n=1</script><p>AWS</p><p>GCP</p></body>"
    b = "<body><script>n=99887</script><p>AWS</p><p>GCP</p></body>"
    _, ha = extract_and_hash(a)
    _, hb = extract_and_hash(b)
    assert ha == hb


def test_extract_detects_real_content_change() -> None:
    a = "<body><p>AWS</p><p>GCP</p></body>"
    b = "<body><p>AWS</p><p>GCP</p><p>Azure</p></body>"
    _, ha = extract_and_hash(a)
    _, hb = extract_and_hash(b)
    assert ha != hb


def test_hash_is_deterministic() -> None:
    assert compute_hash("hello") == compute_hash("hello")
    assert len(compute_hash("hello")) == 64
