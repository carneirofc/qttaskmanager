"""Local MCP server for the Qt Task Manager.

Exposes read-only system data + the existing read-only scanners over Streamable
HTTP, bound to 127.0.0.1 and gated by a bearer token. Mutating operations are
never executed by the server — they are handed to the :class:`ApprovalBroker`
for explicit human approval (and even then run only as a mock).
"""
from __future__ import annotations

import hmac
import threading
import time

import anyio
import uvicorn
from PySide6.QtCore import QObject, Signal

from mcp.server.fastmcp import FastMCP

from . import mcp_data
from .mcp_approvals import (
    ApprovalBroker, KILL_PROCESS, DISK_CLEANUP, REGISTRY_CLEANUP, LINK_CLEANUP,
)
from .threat_data import scan_threats
from .disk_data import scan_disk_cleanup
from .appdata_data import scan_appdata
from .registry_data import scan_registry
from .links_data import scan_broken_links

_HOST = "127.0.0.1"   # hard-pinned; never configurable

_SCANNERS = {
    "scan_threats": scan_threats,
    "scan_disk_cleanup": scan_disk_cleanup,
    "scan_appdata": scan_appdata,
    "scan_registry": scan_registry,
    "scan_broken_links": scan_broken_links,
}


def build_mcp(settings, broker: ApprovalBroker) -> FastMCP:
    """Construct the FastMCP app with all read-only + request-only tools."""
    mcp = FastMCP("Qt Task Manager", stateless_http=True)

    # ── read-only data ─────────────────────────────────────────────────────────
    @mcp.tool()
    def get_system_metrics() -> dict:
        """CPU, memory, disk and network snapshot for the whole machine."""
        return mcp_data.system_metrics()

    @mcp.tool()
    def list_processes(name: str | None = None, sort_by: str = "cpu",
                       limit: int = 50, min_cpu: float = 0.0,
                       min_mem_mb: float = 0.0) -> list[dict]:
        """List processes, filtered and sorted. sort_by: cpu|mem|pid|name|threads."""
        return mcp_data.list_processes(name, sort_by, limit, min_cpu, min_mem_mb)

    @mcp.tool()
    def get_process(pid: int) -> dict:
        """Detailed read-only info for one process, or an error if it is gone."""
        return mcp_data.process_detail(pid)

    @mcp.tool()
    def list_connections(state: str | None = None, pid: int | None = None,
                         port: int | None = None) -> list[dict]:
        """List inet connections, optionally filtered by state/pid/port."""
        return mcp_data.list_connections(state, pid, port)

    # ── read-only scanners (run off the event loop) ────────────────────────────
    def _make_scanner_tool(fn):
        async def _run() -> dict:
            cancel = threading.Event()  # never set — full scan
            try:
                rows = await anyio.to_thread.run_sync(fn, cancel, _noop)
                return {"count": len(rows), "items": rows}
            except Exception as exc:  # surface, don't crash the server
                return {"error": f"{type(exc).__name__}: {exc}"}
        return _run

    for tool_name, scanner in _SCANNERS.items():
        runner = _make_scanner_tool(scanner)
        runner.__doc__ = f"Run the read-only {tool_name.replace('scan_', '')} scan."
        mcp.tool(name=tool_name)(runner)

    # ── operation requests (human-in-the-loop; never auto-execute) ─────────────
    @mcp.tool()
    def request_kill_process(pid: int) -> dict:
        """Ask a human to approve killing a process. Returns a pending request."""
        rid = broker.submit(KILL_PROCESS, {"pid": pid}, f"Kill process PID {pid}")
        return {"status": "pending", "request_id": rid,
                "note": "Awaiting human approval in the app."}

    @mcp.tool()
    def request_disk_cleanup(paths: list[str]) -> dict:
        """Ask a human to approve deleting the given disk/cache paths."""
        rid = broker.submit(DISK_CLEANUP, {"paths": paths},
                            f"Delete {len(paths)} disk item(s)")
        return {"status": "pending", "request_id": rid,
                "note": "Awaiting human approval in the app."}

    @mcp.tool()
    def request_registry_cleanup(keys: list[str]) -> dict:
        """Ask a human to approve removing the given registry keys/values."""
        rid = broker.submit(REGISTRY_CLEANUP, {"keys": keys},
                            f"Remove {len(keys)} registry key(s)")
        return {"status": "pending", "request_id": rid,
                "note": "Awaiting human approval in the app."}

    @mcp.tool()
    def request_link_cleanup(paths: list[str]) -> dict:
        """Ask a human to approve deleting the given broken shortcut files."""
        rid = broker.submit(LINK_CLEANUP, {"paths": paths},
                            f"Delete {len(paths)} shortcut(s)")
        return {"status": "pending", "request_id": rid,
                "note": "Awaiting human approval in the app."}

    @mcp.tool()
    def get_operation_status(request_id: str) -> dict:
        """Poll the status/result of a previously requested operation."""
        return broker.status(request_id)

    @mcp.tool()
    def list_pending_operations() -> list[dict]:
        """List operations still awaiting human approval."""
        return [r.to_dict() for r in broker.pending()]

    return mcp


def _noop(_msg: str) -> None:
    """Progress callback sink for scanners running under MCP."""


class TokenAuthMiddleware:
    """Pure ASGI middleware — require ``Authorization: Bearer <token>``."""

    def __init__(self, app, token: str):
        self._app = app
        self._token = token

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        auth = headers.get(b"authorization", b"").decode("latin-1")
        if not self._authorized(auth):
            await self._reject(send)
            return
        await self._app(scope, receive, send)

    def _authorized(self, header: str) -> bool:
        prefix = "Bearer "
        if not header.startswith(prefix) or not self._token:
            return False
        provided = header[len(prefix):]
        return hmac.compare_digest(provided, self._token)

    async def _reject(self, send) -> None:
        body = b'{"error":"unauthorized"}'
        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [(b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode())],
        })
        await send({"type": "http.response.body", "body": body})


class McpServerManager(QObject):
    """Owns the uvicorn server on a daemon thread; safe next to the Qt loop."""

    state_changed = Signal(bool)   # True = listening, False = stopped
    error = Signal(str)

    def __init__(self, settings, broker: ApprovalBroker, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._broker = broker
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self._running = False

    @property
    def endpoint_url(self) -> str:
        return f"http://{_HOST}:{self._settings.mcp_port()}/mcp"

    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        port = self._settings.mcp_port()
        mcp = build_mcp(self._settings, self._broker)
        app = TokenAuthMiddleware(mcp.streamable_http_app(), self._settings.mcp_token())
        config = uvicorn.Config(app, host=_HOST, port=port, log_level="warning")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()

        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if getattr(self._server, "started", False):
                self._running = True
                self.state_changed.emit(True)
                return
            if not self._thread.is_alive():          # bind failed / crashed
                self._server = self._thread = None
                self.error.emit(
                    f"Could not start MCP server on port {port} — is it already in use?"
                )
                return
            time.sleep(0.02)
        self.error.emit("MCP server did not finish starting in time.")

    def stop(self) -> None:
        if not self._running:
            return
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        self._server = self._thread = None
        self._running = False
        self.state_changed.emit(False)

    def restart(self) -> None:
        self.stop()
        self.start()
