"""Proof that the Free build runs with the paid modules physically absent.

This test exists only in the public distribution. There is no ``modules/``
package here, so the loader must resolve to zero modules and the product must
still function end to end.
"""

from __future__ import annotations

import importlib.util

import pytest

from subprocessorwatch.core.bootstrap import build_context
from subprocessorwatch.core.licensing import Tier


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SPW_HOME", str(tmp_path))
    monkeypatch.delenv("SPW_LICENSE_KEY", raising=False)
    return tmp_path


def test_paid_modules_are_not_present() -> None:
    # The premium/pro packages must NOT exist in the Free distribution.
    assert importlib.util.find_spec("subprocessorwatch.modules") is None


def test_free_product_runs_without_modules(home) -> None:
    ctx = build_context()
    assert ctx.tier is Tier.FREE
    assert ctx.loaded_modules == []
    assert ctx.registry.exporters == {}

    # Core workflow still works: add up to the free cap.
    for i in range(3):
        ctx.service.add_vendor(f"V{i}", f"https://v{i}.example")
    assert ctx.store.count_active_vendors() == 3
    ctx.close()
