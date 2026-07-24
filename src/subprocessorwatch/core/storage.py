"""SQLite persistence layer.

A thin, dependency-free repository over ``sqlite3``. One long-lived connection
per :class:`Storage` instance keeps ``:memory:`` databases usable in tests
(an in-memory DB vanishes the moment its last connection closes).

Design choices:
    * ``row_factory = sqlite3.Row`` so rows map to models by column name.
    * Foreign keys are enforced (off by default in SQLite).
    * ``added``/``removed`` line lists on a Change are stored as JSON text — a
      pragmatic denormalisation; these are read-mostly audit artefacts, never
      queried by element.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Optional

from .models import Change, Snapshot, Vendor, utcnow_iso

_SCHEMA = """
CREATE TABLE IF NOT EXISTS vendors (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    url         TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    active      INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS snapshots (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id      INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    fetched_at     TEXT    NOT NULL,
    content_hash   TEXT    NOT NULL,
    raw_html       TEXT    NOT NULL,
    extracted_text TEXT    NOT NULL,
    http_status    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snapshots_vendor ON snapshots(vendor_id, id);

CREATE TABLE IF NOT EXISTS changes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id        INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    detected_at      TEXT    NOT NULL,
    change_type      TEXT    NOT NULL,
    from_snapshot_id INTEGER REFERENCES snapshots(id) ON DELETE SET NULL,
    to_snapshot_id   INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    added_json       TEXT    NOT NULL DEFAULT '[]',
    removed_json     TEXT    NOT NULL DEFAULT '[]',
    summary          TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_changes_vendor ON changes(vendor_id, id);
"""


class Storage:
    """Repository over a SQLite database."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False lets the Premium scheduler (L5) reach the DB
        # from its worker thread; the RLock below serialises every access so
        # that relaxation stays safe.
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            # WAL lets the dashboard (reader process) run concurrently with
            # `spw watch` (writer process) without "database is locked" errors;
            # busy_timeout makes brief contention wait instead of failing.
            # (No-op on :memory:, which has no on-disk journal.)
            self._conn.execute("PRAGMA journal_mode = WAL;")
            self._conn.execute("PRAGMA busy_timeout = 5000;")
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- vendors -----------------------------------------------------------
    def add_vendor(self, name: str, url: str) -> Vendor:
        created = utcnow_iso()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO vendors (name, url, created_at, active) VALUES (?, ?, ?, 1)",
                (name, url, created),
            )
            self._conn.commit()
        return Vendor(id=cur.lastrowid, name=name, url=url, created_at=created, active=True)

    def get_vendor(self, vendor_id: int) -> Optional[Vendor]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM vendors WHERE id = ?", (vendor_id,)
            ).fetchone()
        return self._row_to_vendor(row) if row else None

    def get_vendor_by_name(self, name: str) -> Optional[Vendor]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM vendors WHERE name = ?", (name,)
            ).fetchone()
        return self._row_to_vendor(row) if row else None

    def list_vendors(self, active_only: bool = True) -> list[Vendor]:
        sql = "SELECT * FROM vendors"
        if active_only:
            sql += " WHERE active = 1"
        sql += " ORDER BY name COLLATE NOCASE"
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
        return [self._row_to_vendor(r) for r in rows]

    def count_active_vendors(self) -> int:
        with self._lock:
            return int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM vendors WHERE active = 1"
                ).fetchone()[0]
            )

    def set_vendor_active(self, vendor_id: int, active: bool) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE vendors SET active = ? WHERE id = ?",
                (1 if active else 0, vendor_id),
            )
            self._conn.commit()

    # -- snapshots ---------------------------------------------------------
    def add_snapshot(self, snap: Snapshot) -> Snapshot:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO snapshots
                   (vendor_id, fetched_at, content_hash, raw_html, extracted_text, http_status)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    snap.vendor_id,
                    snap.fetched_at,
                    snap.content_hash,
                    snap.raw_html,
                    snap.extracted_text,
                    snap.http_status,
                ),
            )
            self._conn.commit()
        snap.id = cur.lastrowid
        return snap

    def latest_snapshot(self, vendor_id: int) -> Optional[Snapshot]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM snapshots WHERE vendor_id = ? ORDER BY id DESC LIMIT 1",
                (vendor_id,),
            ).fetchone()
        return self._row_to_snapshot(row) if row else None

    def get_snapshot(self, snapshot_id: int) -> Optional[Snapshot]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM snapshots WHERE id = ?", (snapshot_id,)
            ).fetchone()
        return self._row_to_snapshot(row) if row else None

    def count_snapshots(self, vendor_id: int) -> int:
        """Count snapshots without loading their (potentially large) rows."""
        with self._lock:
            return int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM snapshots WHERE vendor_id = ?",
                    (vendor_id,),
                ).fetchone()[0]
            )

    def list_snapshots(self, vendor_id: int, limit: int = 50) -> list[Snapshot]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM snapshots WHERE vendor_id = ? ORDER BY id DESC LIMIT ?",
                (vendor_id, limit),
            ).fetchall()
        return [self._row_to_snapshot(r) for r in rows]

    def purge_old_raw_html(self, keep_last_per_vendor: int) -> int:
        """Blank ``raw_html`` on snapshots beyond the most-recent N per vendor.

        Retention reclaims space *without* deleting snapshot rows — deleting a
        snapshot would cascade-delete the change records that reference it,
        destroying the audit trail. We keep the row (and its ``extracted_text``
        + ``content_hash``) and only drop the heavy raw HTML blob.

        Returns the number of snapshots purged.
        """
        purged = 0
        with self._lock:
            vendor_ids = [
                r[0] for r in self._conn.execute("SELECT id FROM vendors").fetchall()
            ]
            for vid in vendor_ids:
                ids = [
                    r[0]
                    for r in self._conn.execute(
                        "SELECT id FROM snapshots WHERE vendor_id = ? ORDER BY id DESC",
                        (vid,),
                    ).fetchall()
                ]
                old_ids = ids[keep_last_per_vendor:]
                for sid in old_ids:
                    cur = self._conn.execute(
                        "UPDATE snapshots SET raw_html = '' "
                        "WHERE id = ? AND raw_html != ''",
                        (sid,),
                    )
                    purged += cur.rowcount
            self._conn.commit()
        return purged

    # -- changes -----------------------------------------------------------
    def add_change(self, change: Change) -> Change:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO changes
                   (vendor_id, detected_at, change_type, from_snapshot_id,
                    to_snapshot_id, added_json, removed_json, summary)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    change.vendor_id,
                    change.detected_at,
                    change.change_type,
                    change.from_snapshot_id,
                    change.to_snapshot_id,
                    json.dumps(change.added),
                    json.dumps(change.removed),
                    change.summary,
                ),
            )
            self._conn.commit()
        change.id = cur.lastrowid
        return change

    def list_changes(
        self, vendor_id: int | None = None, limit: int = 100
    ) -> list[Change]:
        with self._lock:
            if vendor_id is None:
                rows = self._conn.execute(
                    "SELECT * FROM changes ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM changes WHERE vendor_id = ? ORDER BY id DESC LIMIT ?",
                    (vendor_id, limit),
                ).fetchall()
        return [self._row_to_change(r) for r in rows]

    # -- row mappers -------------------------------------------------------
    @staticmethod
    def _row_to_vendor(row: sqlite3.Row) -> Vendor:
        return Vendor(
            id=row["id"],
            name=row["name"],
            url=row["url"],
            created_at=row["created_at"],
            active=bool(row["active"]),
        )

    @staticmethod
    def _row_to_snapshot(row: sqlite3.Row) -> Snapshot:
        return Snapshot(
            id=row["id"],
            vendor_id=row["vendor_id"],
            fetched_at=row["fetched_at"],
            content_hash=row["content_hash"],
            raw_html=row["raw_html"],
            extracted_text=row["extracted_text"],
            http_status=row["http_status"],
        )

    @staticmethod
    def _row_to_change(row: sqlite3.Row) -> Change:
        return Change(
            id=row["id"],
            vendor_id=row["vendor_id"],
            detected_at=row["detected_at"],
            change_type=row["change_type"],
            from_snapshot_id=row["from_snapshot_id"],
            to_snapshot_id=row["to_snapshot_id"],
            added=json.loads(row["added_json"]),
            removed=json.loads(row["removed_json"]),
            summary=row["summary"],
        )
