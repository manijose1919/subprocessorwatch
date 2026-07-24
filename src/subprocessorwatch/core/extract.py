"""HTML → normalised text extraction and content hashing.

Why normalise before hashing/diffing? Raw HTML changes on every request for
reasons irrelevant to sub-processors: CSRF tokens, analytics nonces, rotating
ad markup, minified-bundle hashes. Diffing raw HTML would fire false "changes"
constantly. We therefore strip non-content tags, reduce to visible text, and
collapse whitespace so the signal we hash is the *human-readable content* — the
thing a privacy analyst actually reviews.
"""

from __future__ import annotations

import hashlib
import re

from bs4 import BeautifulSoup

# Tags whose contents are never part of the visible sub-processor disclosure.
_STRIP_TAGS = ("script", "style", "noscript", "template", "svg")

_WS = re.compile(r"[ \t ]+")


def extract_text(html: str) -> str:
    """Return normalised, visible text from an HTML document.

    Uses the stdlib ``html.parser`` backend (no lxml dependency). Output is a
    newline-delimited list of non-empty, whitespace-collapsed lines — a stable
    representation suitable for line-oriented diffing.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(_STRIP_TAGS):
        tag.decompose()

    raw = soup.get_text("\n")
    lines: list[str] = []
    for line in raw.splitlines():
        collapsed = _WS.sub(" ", line).strip()
        if collapsed:
            lines.append(collapsed)
    return "\n".join(lines)


def compute_hash(text: str) -> str:
    """Deterministic SHA-256 hex digest of normalised text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_and_hash(html: str) -> tuple[str, str]:
    """Convenience: return ``(normalised_text, content_hash)``."""
    text = extract_text(html)
    return text, compute_hash(text)
