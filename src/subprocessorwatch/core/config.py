"""Runtime configuration and path resolution.

Configuration precedence (highest wins):
    1. Environment variables (``SPW_*``)
    2. ``<home>/spw.toml`` (read with the stdlib ``tomllib``)
    3. Built-in defaults

The "home" directory holds the SQLite database, snapshots, and evidence packs.
It defaults to ``~/.subprocessorwatch`` but can be redirected with ``SPW_HOME``
(critical for tests, CI, and portable installs).
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def default_home() -> Path:
    override = os.environ.get("SPW_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".subprocessorwatch"


@dataclass
class Config:
    """Resolved runtime configuration."""

    home: Path
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8787
    request_timeout: float = 20.0
    user_agent: str = "SubProcessorWatch/0.1 (+https://subprocessorwatch.local)"
    max_content_bytes: int = 5_000_000  # 5 MB hard ceiling per fetched page
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def db_path(self) -> Path:
        return self.home / "spw.db"

    @property
    def snapshots_dir(self) -> Path:
        return self.home / "snapshots"

    @property
    def evidence_dir(self) -> Path:
        return self.home / "evidence"

    def ensure_dirs(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as fh:
        return tomllib.load(fh)


def load_config(home: Path | None = None) -> Config:
    """Build a :class:`Config` from env vars, an optional TOML file, defaults."""
    resolved_home = Path(home).expanduser() if home else default_home()
    file_cfg = _load_toml(resolved_home / "spw.toml")

    def pick(env_key: str, toml_key: str, default: Any) -> Any:
        if env_key in os.environ:
            return os.environ[env_key]
        return file_cfg.get(toml_key, default)

    cfg = Config(
        home=resolved_home,
        dashboard_host=str(pick("SPW_DASHBOARD_HOST", "dashboard_host", "127.0.0.1")),
        dashboard_port=int(pick("SPW_DASHBOARD_PORT", "dashboard_port", 8787)),
        request_timeout=float(pick("SPW_REQUEST_TIMEOUT", "request_timeout", 20.0)),
        max_content_bytes=int(
            pick("SPW_MAX_CONTENT_BYTES", "max_content_bytes", 5_000_000)
        ),
        user_agent=str(
            pick(
                "SPW_USER_AGENT",
                "user_agent",
                "SubProcessorWatch/0.1 (+https://subprocessorwatch.local)",
            )
        ),
        extra={k: v for k, v in file_cfg.items()},
    )
    return cfg
