"""Human-in-the-loop approval broker.

An MCP operation tool never mutates anything on its own. Instead it hands an
:class:`ApprovalRequest` to the :class:`ApprovalBroker` (thread-safe), which
surfaces it to the Qt UI via a queued signal. Only after a human clicks
*Approve* does the request "execute" — and execution is a **mock (no-op)** that
records what it *would* have done. Nothing here kills, deletes or modifies
anything.
"""
from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, Signal

# The four operation kinds the MCP server may request.
KILL_PROCESS = "kill_process"
DISK_CLEANUP = "disk_cleanup"
REGISTRY_CLEANUP = "registry_cleanup"
LINK_CLEANUP = "link_cleanup"

_NOTHING = " (nothing was actually done)"

# Each kind maps to a formatter producing the mocked "would have" result string.
_MOCK_EXECUTORS: dict[str, Callable[[dict], str]] = {
    KILL_PROCESS: lambda p: f"MOCK: would have killed PID {p.get('pid')}{_NOTHING}",
    DISK_CLEANUP: lambda p: (
        f"MOCK: would have deleted {len(p.get('paths', []))} disk item(s){_NOTHING}"
    ),
    REGISTRY_CLEANUP: lambda p: (
        f"MOCK: would have removed {len(p.get('keys', []))} registry key(s){_NOTHING}"
    ),
    LINK_CLEANUP: lambda p: (
        f"MOCK: would have deleted {len(p.get('paths', []))} shortcut(s){_NOTHING}"
    ),
}

# Statuses
PENDING = "pending"
APPROVED = "approved"
DENIED = "denied"
EXPIRED = "expired"

DEFAULT_TIMEOUT = 300.0  # seconds a request may sit unapproved before expiring


@dataclass
class ApprovalRequest:
    id: str
    kind: str
    params: dict
    summary: str
    created: float
    status: str = PENDING
    result: str | None = None

    def to_dict(self) -> dict:
        return {
            "request_id": self.id,
            "kind": self.kind,
            "summary": self.summary,
            "status": self.status,
            "created": self.created,
            "result": self.result,
        }


class ApprovalBroker(QObject):
    """Thread-safe bridge between the MCP server thread and the Qt main thread."""

    # Emitted with the ApprovalRequest. Queued when emitted off the main thread.
    request_added = Signal(object)
    request_resolved = Signal(object)

    def __init__(self, timeout: float = DEFAULT_TIMEOUT,
                 clock: Callable[[], float] = time.time, parent=None):
        super().__init__(parent)
        self._timeout = timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._requests: dict[str, ApprovalRequest] = {}

    # ── server side (any thread) ───────────────────────────────────────────────
    def submit(self, kind: str, params: dict, summary: str) -> str:
        rid = secrets.token_hex(8)
        req = ApprovalRequest(
            id=rid, kind=kind, params=dict(params), summary=summary,
            created=self._clock(),
        )
        with self._lock:
            self._requests[rid] = req
        self.request_added.emit(req)
        return rid

    def status(self, request_id: str) -> dict:
        with self._lock:
            req = self._requests.get(request_id)
            if req is None:
                return {"error": f"unknown request: {request_id}"}
            self._expire_if_due(req)
            return req.to_dict()

    def pending(self) -> list[ApprovalRequest]:
        with self._lock:
            for req in self._requests.values():
                self._expire_if_due(req)
            return [r for r in self._requests.values() if r.status == PENDING]

    # ── UI side (main thread) ──────────────────────────────────────────────────
    def resolve(self, request_id: str, approved: bool) -> None:
        with self._lock:
            req = self._requests.get(request_id)
            if req is None:
                return
            self._expire_if_due(req)
            if req.status != PENDING:      # already resolved or expired
                return
            if approved:
                req.status = APPROVED
                req.result = _mock_execute(req)
            else:
                req.status = DENIED
                req.result = "Denied by user"
            resolved = req
        self.request_resolved.emit(resolved)

    # ── internals ──────────────────────────────────────────────────────────────
    def _expire_if_due(self, req: ApprovalRequest) -> None:
        """Caller must hold the lock."""
        if req.status == PENDING and (self._clock() - req.created) > self._timeout:
            req.status = EXPIRED
            req.result = "Expired before approval"


def _mock_execute(req: ApprovalRequest) -> str:
    fmt = _MOCK_EXECUTORS.get(req.kind)
    if fmt is None:
        return f"MOCK: unknown operation '{req.kind}'{_NOTHING}"
    return fmt(req.params)
