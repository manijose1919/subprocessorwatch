"""Module loader — the single bridge between core and paid modules.

Given the active :class:`Tier`, import the permitted module packages and call
their ``register(registry, cfg)`` entry point. This is deliberately the *only*
place in the codebase that references ``subprocessorwatch.modules``.

Public build resilience: if a module package has been physically removed (as in
``/public-free-build``), the import raises ``ModuleNotFoundError`` and we skip
it silently — the Free product keeps working with zero paid code present.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from .core.licensing import Tier

if TYPE_CHECKING:  # avoid import cycles at runtime
    from .core.config import Config
    from .core.registry import Registry

# Higher tiers layer on top of lower ones (Pro also loads Premium features).
MODULES_FOR_TIER: dict[Tier, list[str]] = {
    Tier.FREE: [],
    Tier.PREMIUM: ["subprocessorwatch.modules.premium"],
    Tier.PRO: [
        "subprocessorwatch.modules.premium",
        "subprocessorwatch.modules.pro",
    ],
}


def load_modules(registry: "Registry", tier: Tier, cfg: "Config") -> list[str]:
    """Load and register every module permitted for ``tier``.

    Returns the list of successfully loaded module paths.
    """
    loaded: list[str] = []
    for modpath in MODULES_FOR_TIER.get(tier, []):
        try:
            module = importlib.import_module(modpath)
        except ModuleNotFoundError:
            # Module stripped from this build (e.g. public Free distribution).
            continue
        register = getattr(module, "register", None)
        if callable(register):
            register(registry, cfg)
            loaded.append(modpath)
    return loaded
