"""Application bootstrap — assembles the runtime object graph.

Order matters: the ``MonitorService`` is created and registered *before* modules
load, because paid modules (e.g. the Premium scheduler) reach for
``registry.services['monitor']`` at registration time to schedule checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..loader import load_modules
from .config import Config, load_config
from .licensing import Tier, resolve_tier
from .registry import Registry
from .service import MonitorService
from .storage import Storage


@dataclass
class AppContext:
    cfg: Config
    store: Storage
    registry: Registry
    service: MonitorService
    tier: Tier
    loaded_modules: list[str]

    def close(self) -> None:
        self.store.close()


def build_context(
    home: Optional[Path] = None, license_key: Optional[str] = None
) -> AppContext:
    cfg = load_config(home)
    cfg.ensure_dirs()
    tier = resolve_tier(license_key)

    store = Storage(cfg.db_path)
    registry = Registry()
    service = MonitorService(store, cfg, registry, tier)
    registry.register_service("monitor", service)

    loaded = load_modules(registry, tier, cfg)

    return AppContext(
        cfg=cfg,
        store=store,
        registry=registry,
        service=service,
        tier=tier,
        loaded_modules=loaded,
    )
