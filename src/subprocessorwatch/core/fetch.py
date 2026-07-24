"""HTTP fetch engine.

The httpx client is *injectable* (``client=`` parameter). Production callers
let ``fetch_url`` build a configured client; tests pass an ``httpx.Client``
backed by ``httpx.MockTransport`` so the whole suite runs offline and
deterministically — no real vendor pages are hit during testing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from .config import Config


class FetchError(RuntimeError):
    """Raised when a vendor page cannot be retrieved."""


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    html: str


def build_client(cfg: Config) -> httpx.Client:
    return httpx.Client(
        timeout=cfg.request_timeout,
        headers={"User-Agent": cfg.user_agent},
        follow_redirects=True,
    )


def fetch_url(
    url: str, cfg: Config, client: Optional[httpx.Client] = None
) -> FetchResult:
    """Fetch a single URL, returning a :class:`FetchResult`.

    Raises :class:`FetchError` on any transport-level failure (DNS, timeout,
    connection reset, too many redirects). HTTP error *statuses* (404, 503)
    are **not** raised here — they are returned so the caller can record the
    status on the snapshot and surface "page moved / down" as a change signal.
    """
    owns_client = client is None
    client = client or build_client(cfg)
    try:
        resp = client.get(url)
        # Resource-exhaustion guard: reject bodies larger than the configured
        # ceiling before we buffer their text or persist raw_html to SQLite.
        declared = resp.headers.get("content-length")
        if declared is not None and declared.isdigit():
            if int(declared) > cfg.max_content_bytes:
                raise FetchError(
                    f"{url}: response too large "
                    f"({declared} bytes > {cfg.max_content_bytes} limit)"
                )
        if len(resp.content) > cfg.max_content_bytes:
            raise FetchError(
                f"{url}: response too large "
                f"({len(resp.content)} bytes > {cfg.max_content_bytes} limit)"
            )
        return FetchResult(
            url=url,
            final_url=str(resp.url),
            status=resp.status_code,
            html=resp.text,
        )
    except httpx.HTTPError as exc:
        raise FetchError(f"failed to fetch {url}: {exc}") from exc
    finally:
        if owns_client:
            client.close()
