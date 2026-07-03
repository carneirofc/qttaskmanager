"""Centralised application settings, backed by QSettings.

On Windows QSettings persists to HKCU\\Software\\QtProcMan — so preferences
(theme, refresh interval, window geometry) survive across runs.
"""
from __future__ import annotations

import secrets

from PySide6.QtCore import QSettings

from .theme import DEFAULT_THEME, THEMES

_ORG = "QtProcMan"
_APP = "QtProcMan"

DEFAULT_INTERVAL_MS = 1000
DEFAULT_MCP_PORT = 8765
_MCP_PORT_MIN = 1024
_MCP_PORT_MAX = 65535
# (label, milliseconds) — offered in the Settings dialog.
INTERVAL_CHOICES: list[tuple[str, int]] = [
    ("0.5 seconds", 500),
    ("1 second", 1000),
    ("2 seconds", 2000),
    ("5 seconds", 5000),
    ("10 seconds", 10000),
]


class AppSettings:
    def __init__(self, settings: QSettings | None = None):
        # Tests inject an isolated QSettings; production uses the native store.
        self._s = settings if settings is not None else QSettings(_ORG, _APP)

    # ── theme ──────────────────────────────────────────────────────────────────
    def theme(self) -> str:
        value = self._s.value("theme", DEFAULT_THEME)
        return value if value in THEMES else DEFAULT_THEME

    def set_theme(self, name: str) -> None:
        self._s.setValue("theme", name)

    # ── refresh interval ───────────────────────────────────────────────────────
    def interval_ms(self, default: int = DEFAULT_INTERVAL_MS) -> int:
        try:
            value = int(self._s.value("interval_ms", default))
        except (TypeError, ValueError):
            return default
        return value if value >= 200 else default

    def set_interval_ms(self, ms: int) -> None:
        self._s.setValue("interval_ms", int(ms))

    # ── window geometry ────────────────────────────────────────────────────────
    def geometry(self):
        return self._s.value("geometry")  # QByteArray or None

    def set_geometry(self, data) -> None:
        self._s.setValue("geometry", data)

    # ── MCP server ─────────────────────────────────────────────────────────────
    def mcp_enabled(self) -> bool:
        value = self._s.value("mcp/enabled", False)
        if isinstance(value, str):            # INI backend stores as string
            return value.lower() in ("true", "1", "yes")
        return bool(value)

    def set_mcp_enabled(self, enabled: bool) -> None:
        self._s.setValue("mcp/enabled", bool(enabled))

    def mcp_port(self) -> int:
        try:
            port = int(self._s.value("mcp/port", DEFAULT_MCP_PORT))
        except (TypeError, ValueError):
            return DEFAULT_MCP_PORT
        return port if _MCP_PORT_MIN <= port <= _MCP_PORT_MAX else DEFAULT_MCP_PORT

    def set_mcp_port(self, port: int) -> None:
        self._s.setValue("mcp/port", int(port))

    def mcp_token(self) -> str:
        """Return the bearer token, generating a durable one on first access."""
        token = self._s.value("mcp/token", "")
        if not token:
            token = secrets.token_urlsafe(32)
            self._s.setValue("mcp/token", token)
        return token

    def regenerate_mcp_token(self) -> str:
        token = secrets.token_urlsafe(32)
        self._s.setValue("mcp/token", token)
        return token

    # ── persistence ────────────────────────────────────────────────────────────
    def sync(self) -> None:
        self._s.sync()
