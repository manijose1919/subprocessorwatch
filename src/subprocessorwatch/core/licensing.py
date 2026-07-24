"""Tier gate & license-key verification.

License keys look like ``SPW-PREMIUM-XXXXXXXXXXXXXXXX``. The trailing token is a
truncated HMAC-SHA256 of the tier name under a build secret, so a key cannot be
forged or edited (change ``FREE``→``PRO`` and the signature no longer matches).

NOTE: in a real commercial deployment the signing secret lives only on the
licensing server and keys are minted there. The embedded secret here makes the
product fully demoable offline (``spw license issue pro``) — it is intentionally
a *soft* gate: it segments features and enforces limits, it is not DRM.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
from enum import Enum
from typing import Any, Optional

_SIGNING_SECRET = b"spw-demo-signing-key-v1-do-not-use-in-prod"
_KEY_PREFIX = "SPW"
_TOKEN_LEN = 16


class Tier(str, Enum):
    FREE = "free"
    PREMIUM = "premium"
    PRO = "pro"


class LicenseError(RuntimeError):
    """Raised when a license key is malformed, unknown, or tampered with."""


# Feature matrix. ``max_vendors=None`` means unlimited.
TIER_LIMITS: dict[Tier, dict[str, Any]] = {
    Tier.FREE: {
        "max_vendors": 3,
        "scheduling": False,
        "alerts": False,
        "structured_extraction": False,
        "csv_export": False,
        "evidence_packs": False,
        "dpa_tracking": False,
        "api": False,
        "retention": False,
    },
    Tier.PREMIUM: {
        "max_vendors": 50,
        "scheduling": True,
        "alerts": True,
        "structured_extraction": True,
        "csv_export": True,
        "evidence_packs": False,
        "dpa_tracking": False,
        "api": False,
        "retention": False,
    },
    Tier.PRO: {
        "max_vendors": None,
        "scheduling": True,
        "alerts": True,
        "structured_extraction": True,
        "csv_export": True,
        "evidence_packs": True,
        "dpa_tracking": True,
        "api": True,
        "retention": True,
    },
}


def _sign(tier_value: str) -> str:
    digest = hmac.new(_SIGNING_SECRET, tier_value.encode(), hashlib.sha256).digest()
    return base64.b32encode(digest).decode("ascii").rstrip("=")[:_TOKEN_LEN]


def issue_key(tier: Tier) -> str:
    """Mint a valid key for a tier (demo / self-service provisioning)."""
    return f"{_KEY_PREFIX}-{tier.value.upper()}-{_sign(tier.value)}"


def verify_key(key: str) -> Tier:
    """Return the :class:`Tier` a key grants, or raise :class:`LicenseError`."""
    parts = key.strip().split("-", 2)
    if len(parts) != 3 or parts[0] != _KEY_PREFIX:
        raise LicenseError("malformed license key")
    _, tier_name, token = parts
    try:
        tier = Tier(tier_name.lower())
    except ValueError as exc:
        raise LicenseError(f"unknown tier '{tier_name}'") from exc
    if not hmac.compare_digest(_sign(tier.value), token):
        raise LicenseError("invalid license signature (key tampered or corrupt)")
    return tier


def resolve_tier(key: Optional[str] = None) -> Tier:
    """Resolve the active tier from an explicit key or ``SPW_LICENSE_KEY``.

    No key ⇒ FREE. A present-but-invalid key raises, rather than silently
    downgrading — an operator who *thinks* they are on Pro must be told loudly
    that their key is bad, not have alerts silently disabled.
    """
    key = key if key is not None else os.environ.get("SPW_LICENSE_KEY")
    if not key:
        return Tier.FREE
    return verify_key(key)


def limits_for(tier: Tier) -> dict[str, Any]:
    return dict(TIER_LIMITS[tier])


def feature_enabled(tier: Tier, feature: str) -> bool:
    return bool(TIER_LIMITS[tier].get(feature, False))
