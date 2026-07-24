"""The plugin Registry — the core's extension surface.

The Free core owns this object and *emits* into it. Paid modules (Premium/Pro)
receive it at load time and *subscribe* to hooks or register exporters,
commands, and dashboard panels. Crucially, the core never imports the modules;
the dependency arrow points inward only. Strip the ``modules/`` directory and
the core still runs — nothing has subscribed, so every ``emit`` is a no-op.

Hook isolation: a misbehaving module hook must never crash a monitoring run.
``emit`` therefore traps exceptions per-subscriber and records them, so one
broken alert integration can't stop the others (or the check itself).
"""

from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable

# Event names emitted by the core orchestration service.
EVENT_CHECK_COMPLETE = "check_complete"    # fired after every vendor check
EVENT_CHANGE_DETECTED = "change_detected"  # fired only when content MODIFIED


@dataclass
class Registry:
    _hooks: dict[str, list[Callable[..., Any]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    exporters: dict[str, Callable[..., Any]] = field(default_factory=dict)
    cli_commands: list[Callable[..., Any]] = field(default_factory=list)
    dashboard_panels: list[Callable[..., Any]] = field(default_factory=list)
    services: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    # -- subscription ------------------------------------------------------
    def subscribe(self, event: str, fn: Callable[..., Any]) -> None:
        self._hooks[event].append(fn)

    def emit(self, event: str, **payload: Any) -> None:
        for fn in list(self._hooks.get(event, ())):
            try:
                fn(**payload)
            except Exception as exc:  # isolate a faulty module hook
                msg = f"[registry] hook for '{event}' failed: {exc!r}"
                self.errors.append(msg)
                print(msg, file=sys.stderr)

    def subscriber_count(self, event: str) -> int:
        return len(self._hooks.get(event, ()))

    # -- registrations -----------------------------------------------------
    def register_exporter(self, name: str, fn: Callable[..., Any]) -> None:
        self.exporters[name] = fn

    def register_command(self, fn: Callable[..., Any]) -> None:
        self.cli_commands.append(fn)

    def register_panel(self, fn: Callable[..., Any]) -> None:
        self.dashboard_panels.append(fn)

    def register_service(self, name: str, obj: Any) -> None:
        self.services[name] = obj
