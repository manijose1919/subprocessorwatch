"""Layer 1 tests — storage & data models."""

from __future__ import annotations

import threading

import pytest

from subprocessorwatch.core.config import load_config
from subprocessorwatch.core.models import Change, ChangeType, Snapshot
from subprocessorwatch.core.storage import Storage


@pytest.fixture()
def store() -> Storage:
    s = Storage(":memory:")
    yield s
    s.close()


def _snap(vendor_id: int, h: str, text: str = "acme, aws") -> Snapshot:
    return Snapshot(
        id=None,
        vendor_id=vendor_id,
        fetched_at="2026-07-24T00:00:00+00:00",
        content_hash=h,
        raw_html="<html></html>",
        extracted_text=text,
        http_status=200,
    )


def test_add_and_get_vendor(store: Storage) -> None:
    v = store.add_vendor("Acme", "https://acme.example/subprocessors")
    assert v.id is not None
    fetched = store.get_vendor(v.id)
    assert fetched is not None
    assert fetched.name == "Acme"
    assert fetched.active is True


def test_vendor_name_is_unique(store: Storage) -> None:
    store.add_vendor("Acme", "https://acme.example/a")
    with pytest.raises(Exception):
        store.add_vendor("Acme", "https://acme.example/b")


def test_get_vendor_by_name_and_missing(store: Storage) -> None:
    store.add_vendor("Acme", "https://acme.example/a")
    assert store.get_vendor_by_name("Acme") is not None
    assert store.get_vendor_by_name("Nope") is None
    assert store.get_vendor(999) is None


def test_count_and_deactivate(store: Storage) -> None:
    v1 = store.add_vendor("Acme", "https://a.example")
    store.add_vendor("Globex", "https://g.example")
    assert store.count_active_vendors() == 2
    store.set_vendor_active(v1.id, False)
    assert store.count_active_vendors() == 1
    assert len(store.list_vendors(active_only=True)) == 1
    assert len(store.list_vendors(active_only=False)) == 2


def test_snapshot_roundtrip_and_latest(store: Storage) -> None:
    v = store.add_vendor("Acme", "https://a.example")
    s1 = store.add_snapshot(_snap(v.id, "hash1", "acme, aws"))
    s2 = store.add_snapshot(_snap(v.id, "hash2", "acme, aws, gcp"))
    assert s1.id is not None and s2.id is not None
    latest = store.latest_snapshot(v.id)
    assert latest is not None and latest.id == s2.id
    assert store.latest_snapshot(999) is None
    assert len(store.list_snapshots(v.id)) == 2
    assert store.count_snapshots(v.id) == 2
    assert store.count_snapshots(999) == 0


def test_change_roundtrip_preserves_lists(store: Storage) -> None:
    v = store.add_vendor("Acme", "https://a.example")
    s1 = store.add_snapshot(_snap(v.id, "hash1"))
    s2 = store.add_snapshot(_snap(v.id, "hash2"))
    change = Change(
        id=None,
        vendor_id=v.id,
        detected_at="2026-07-24T00:00:00+00:00",
        change_type=ChangeType.MODIFIED.value,
        from_snapshot_id=s1.id,
        to_snapshot_id=s2.id,
        added=["+ gcp (Google Cloud)"],
        removed=["- azure (Microsoft)"],
        summary="1 added, 1 removed",
    )
    saved = store.add_change(change)
    assert saved.id is not None
    got = store.list_changes(v.id)[0]
    assert got.added == ["+ gcp (Google Cloud)"]
    assert got.removed == ["- azure (Microsoft)"]
    assert got.change_type == "modified"


def test_foreign_key_enforced(store: Storage) -> None:
    # snapshot referencing a non-existent vendor must be rejected
    with pytest.raises(Exception):
        store.add_snapshot(_snap(vendor_id=424242, h="x"))


def test_storage_is_thread_safe(store: Storage) -> None:
    # Regression guard: the Premium scheduler (L5) writes from a worker thread.
    # Before the check_same_thread=False + RLock fix this raised ProgrammingError.
    errors: list[Exception] = []

    def worker() -> None:
        try:
            store.add_vendor("Threaded", "https://t.example")
        except Exception as exc:  # pragma: no cover - only on regression
            errors.append(exc)

    t = threading.Thread(target=worker)
    t.start()
    t.join()

    assert not errors, f"cross-thread write failed: {errors}"
    assert store.get_vendor_by_name("Threaded") is not None


def test_config_home_override(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SPW_HOME", str(tmp_path))
    cfg = load_config()
    assert cfg.home == tmp_path
    cfg.ensure_dirs()
    assert cfg.snapshots_dir.is_dir()
    assert cfg.db_path == tmp_path / "spw.db"
