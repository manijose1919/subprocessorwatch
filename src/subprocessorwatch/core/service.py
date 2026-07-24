"""Orchestration service — the core monitoring workflow.

``MonitorService`` wires the pipeline together:

    fetch → extract → diff → persist snapshot → persist change → emit events

It also enforces the tier's vendor limit at ``add_vendor`` time. Paid modules
react to the emitted events (alerts, evidence packs) without the core knowing
they exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from .config import Config
from .diff import DiffResult, diff_texts
from .extract import extract_and_hash
from .fetch import build_client, fetch_url
from .licensing import LicenseError, Tier, limits_for
from .models import Change, ChangeType, Snapshot, Vendor, utcnow_iso
from .registry import EVENT_CHANGE_DETECTED, EVENT_CHECK_COMPLETE, Registry
from .storage import Storage


@dataclass
class CheckOutcome:
    vendor: Vendor
    snapshot: Snapshot
    diff: DiffResult
    change: Optional[Change]


class MonitorService:
    def __init__(
        self,
        store: Storage,
        cfg: Config,
        registry: Registry,
        tier: Tier = Tier.FREE,
    ) -> None:
        self.store = store
        self.cfg = cfg
        self.registry = registry
        self.tier = tier

    # -- vendor management -------------------------------------------------
    def add_vendor(self, name: str, url: str) -> Vendor:
        """Add a vendor, enforcing the active tier's vendor ceiling."""
        max_vendors = limits_for(self.tier)["max_vendors"]
        if max_vendors is not None and self.store.count_active_vendors() >= max_vendors:
            raise LicenseError(
                f"{self.tier.value.title()} tier is limited to {max_vendors} "
                f"vendors. Upgrade to monitor more."
            )
        if self.store.get_vendor_by_name(name) is not None:
            raise ValueError(f"vendor '{name}' already exists")
        return self.store.add_vendor(name, url)

    # -- the core check ----------------------------------------------------
    def check_vendor(
        self, vendor: Vendor, client: Optional[httpx.Client] = None
    ) -> CheckOutcome:
        """Fetch, diff against the last snapshot, persist, and emit events."""
        previous = self.store.latest_snapshot(vendor.id)
        result = fetch_url(vendor.url, self.cfg, client=client)
        text, content_hash = extract_and_hash(result.html)

        snapshot = self.store.add_snapshot(
            Snapshot(
                id=None,
                vendor_id=vendor.id,
                fetched_at=utcnow_iso(),
                content_hash=content_hash,
                raw_html=result.html,
                extracted_text=text,
                http_status=result.status,
            )
        )

        diff = diff_texts(previous.extracted_text if previous else None, text)

        change: Optional[Change] = None
        if diff.change_type is not ChangeType.UNCHANGED:
            change = self.store.add_change(
                Change(
                    id=None,
                    vendor_id=vendor.id,
                    detected_at=utcnow_iso(),
                    change_type=diff.change_type.value,
                    from_snapshot_id=previous.id if previous else None,
                    to_snapshot_id=snapshot.id,
                    added=diff.added,
                    removed=diff.removed,
                    summary=diff.summary,
                )
            )

        # Always announce the completed check...
        self.registry.emit(
            EVENT_CHECK_COMPLETE,
            service=self,
            vendor=vendor,
            snapshot=snapshot,
            diff=diff,
            change=change,
        )
        # ...but only fire the "change detected" alert event on real drift,
        # never on the initial baseline capture.
        if change is not None and diff.change_type is ChangeType.MODIFIED:
            self.registry.emit(
                EVENT_CHANGE_DETECTED,
                service=self,
                vendor=vendor,
                change=change,
                diff=diff,
            )

        return CheckOutcome(vendor=vendor, snapshot=snapshot, diff=diff, change=change)

    def check_all(
        self, client: Optional[httpx.Client] = None
    ) -> list[CheckOutcome]:
        """Check every active vendor, reusing one pooled HTTP client.

        Building a single client for the whole batch enables keep-alive and
        connection pooling instead of a cold TCP/TLS handshake per vendor.
        """
        outcomes: list[CheckOutcome] = []
        owns_client = client is None
        client = client or build_client(self.cfg)
        try:
            for vendor in self.store.list_vendors(active_only=True):
                outcomes.append(self.check_vendor(vendor, client=client))
        finally:
            if owns_client:
                client.close()
        return outcomes
