"""Core data models for SubProcessorWatch.

Plain dataclasses are used deliberately: they keep the Free core free of a
validation-framework dependency (no pydantic/rust wheels) while still giving us
typed, self-documenting records that map cleanly onto SQLite rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


def utcnow_iso() -> str:
    """Return the current UTC time as a second-precision ISO-8601 string.

    Second precision keeps content hashes and audit timestamps stable and
    human-readable; sub-second jitter adds noise without value here.
    """
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class ChangeType(str, Enum):
    """Classification of a detected snapshot transition."""

    INITIAL = "initial"      # first time we ever saw this vendor page
    MODIFIED = "modified"    # content hash differs from the previous snapshot
    UNCHANGED = "unchanged"  # identical to the previous snapshot


@dataclass
class Vendor:
    """A monitored vendor sub-processor / DPA page."""

    id: Optional[int]
    name: str
    url: str
    created_at: str = field(default_factory=utcnow_iso)
    active: bool = True


@dataclass
class Snapshot:
    """A single fetch of a vendor page at a point in time."""

    id: Optional[int]
    vendor_id: int
    fetched_at: str
    content_hash: str
    raw_html: str
    extracted_text: str
    http_status: int


@dataclass
class Change:
    """A detected difference between two consecutive snapshots."""

    id: Optional[int]
    vendor_id: int
    detected_at: str
    change_type: str
    from_snapshot_id: Optional[int]
    to_snapshot_id: int
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    summary: str = ""
