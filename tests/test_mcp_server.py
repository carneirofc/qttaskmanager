"""Tests for procman.mcp_server — token auth, tool registration, lifecycle.

These spin up a real uvicorn server on an ephemeral port and drive it with httpx.
"""
import asyncio
import os
import socket
import tempfile
import time
import unittest

import httpx
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from procman.settings import AppSettings
from procman.mcp_approvals import ApprovalBroker
from procman import mcp_server


def setUpModule():
    # QApplication (a QCoreApplication subclass) so this coexists with the widget
    # test modules — a process may hold only one application object.
    if QApplication.instance() is None:
        setUpModule.app = QApplication([])


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _settings(port: int, token: str = "secret-test-token") -> AppSettings:
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    s = AppSettings(settings=QSettings(path, QSettings.IniFormat))
    s.set_mcp_port(port)
    s._s.setValue("mcp/token", token)
    return s


class BuildMcpTests(unittest.TestCase):
    def test_registers_expected_tools(self):
        broker = ApprovalBroker()
        mcp = mcp_server.build_mcp(_settings(_free_port()), broker)
        names = {t.name for t in asyncio.run(mcp.list_tools())}
        expected = {
            "get_system_metrics", "list_processes", "get_process",
            "list_connections", "scan_threats", "scan_disk_cleanup",
            "scan_appdata", "scan_registry", "scan_broken_links",
            "request_kill_process", "request_disk_cleanup",
            "request_registry_cleanup", "request_link_cleanup",
            "get_operation_status", "list_pending_operations",
        }
        missing = expected - names
        self.assertFalse(missing, f"missing tools: {missing}")

    def test_no_kill_or_delete_tool_exists(self):
        # Read-only guarantee: no tool that directly mutates. Only request_* ones.
        broker = ApprovalBroker()
        mcp = mcp_server.build_mcp(_settings(_free_port()), broker)
        names = {t.name for t in asyncio.run(mcp.list_tools())}
        for forbidden in ("kill_process", "delete_files", "clear_registry"):
            self.assertNotIn(forbidden, names)


class _RunningServer:
    """Context manager starting a manager and waiting until it is reachable."""

    def __init__(self, settings, broker):
        self.mgr = mcp_server.McpServerManager(settings, broker)

    def __enter__(self):
        self.mgr.start()
        return self.mgr

    def __exit__(self, *exc):
        self.mgr.stop()


class TokenAuthTests(unittest.TestCase):
    def setUp(self):
        self.port = _free_port()
        self.token = "secret-test-token"
        self.settings = _settings(self.port, self.token)
        self.broker = ApprovalBroker()
        self.url = f"http://127.0.0.1:{self.port}/mcp"

    def _post(self, headers):
        # A minimal JSON-RPC-ish body; we only care about the auth gate status.
        return httpx.post(self.url, headers=headers, json={"jsonrpc": "2.0",
                          "method": "ping", "id": 1}, timeout=5)

    def test_missing_token_is_401(self):
        with _RunningServer(self.settings, self.broker):
            r = self._post({})
            self.assertEqual(r.status_code, 401)

    def test_wrong_token_is_401(self):
        with _RunningServer(self.settings, self.broker):
            r = self._post({"Authorization": "Bearer nope"})
            self.assertEqual(r.status_code, 401)

    def test_correct_token_passes_auth(self):
        with _RunningServer(self.settings, self.broker):
            r = self._post({
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json, text/event-stream",
            })
            # Reaches the MCP app — whatever it answers, it is NOT the auth 401.
            self.assertNotEqual(r.status_code, 401)


class ManagerLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.port = _free_port()
        self.settings = _settings(self.port)
        self.broker = ApprovalBroker()
        self.url = f"http://127.0.0.1:{self.port}/mcp"

    def test_start_makes_endpoint_reachable(self):
        mgr = mcp_server.McpServerManager(self.settings, self.broker)
        mgr.start()
        try:
            self.assertTrue(mgr.is_running())
            r = httpx.post(self.url, json={}, timeout=5)  # 401, but reachable
            self.assertEqual(r.status_code, 401)
        finally:
            mgr.stop()

    def test_stop_makes_endpoint_unreachable(self):
        mgr = mcp_server.McpServerManager(self.settings, self.broker)
        mgr.start()
        mgr.stop()
        self.assertFalse(mgr.is_running())
        time.sleep(0.2)
        # No HTTP response is served once stopped — the transport fails outright
        # (connection refused on most hosts; connect-timeout on some Windows
        # setups). Both are httpx.TransportError; either proves it is down.
        with self.assertRaises(httpx.TransportError):
            httpx.post(self.url, json={}, timeout=2)

    def test_double_start_is_noop(self):
        mgr = mcp_server.McpServerManager(self.settings, self.broker)
        mgr.start()
        try:
            mgr.start()  # must not raise or spawn a second server
            self.assertTrue(mgr.is_running())
        finally:
            mgr.stop()

    def test_endpoint_url(self):
        mgr = mcp_server.McpServerManager(self.settings, self.broker)
        self.assertEqual(mgr.endpoint_url, self.url)


if __name__ == "__main__":
    unittest.main()
