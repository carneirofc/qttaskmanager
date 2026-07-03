"""Smoke tests for the MCP tab wiring (widget construction + approvals flow)."""
import os
import tempfile
import unittest

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings

from procman.settings import AppSettings
from procman.mcp_approvals import ApprovalBroker
from procman.mcp_tab import McpTab


def setUpModule():
    if QApplication.instance() is None:
        setUpModule.app = QApplication([])


def _settings(port=8765):
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    s = AppSettings(settings=QSettings(path, QSettings.IniFormat))
    s.set_mcp_port(port)
    return s


class McpTabTests(unittest.TestCase):
    def setUp(self):
        self.settings = _settings(9123)
        self.broker = ApprovalBroker()
        self.tab = McpTab(self.settings, self.broker)

    def test_endpoint_reflects_port(self):
        self.assertEqual(self.tab._endpoint.text(), "http://127.0.0.1:9123/mcp")

    def test_four_client_instruction_tabs(self):
        self.assertEqual(self.tab._inner.count(), 4)

    def test_code_blocks_contain_live_endpoint_and_token(self):
        token = self.settings.mcp_token()
        generic = self.tab._code_edits["Generic MCP client"].toPlainText()
        self.assertIn("http://127.0.0.1:9123/mcp", generic)
        self.assertIn(token, generic)

    def test_pending_request_appears_in_table(self):
        self.broker.submit("kill_process", {"pid": 42}, "Kill PID 42")
        self.assertEqual(self.tab._pending.rowCount(), 1)
        self.assertEqual(self.tab._pending.item(0, 0).text(), "kill_process")

    def test_approve_removes_row_and_logs_history(self):
        rid = self.broker.submit("kill_process", {"pid": 42}, "Kill PID 42")
        self.tab._resolve(rid, approved=True)
        self.assertEqual(self.tab._pending.rowCount(), 0)
        history = self.tab._history.toPlainText()
        self.assertIn("APPROVED", history)
        self.assertIn("MOCK", history)

    def test_deny_logs_denied(self):
        rid = self.broker.submit("disk_cleanup", {"paths": ["a"]}, "Clean 1")
        self.tab._resolve(rid, approved=False)
        self.assertIn("DENIED", self.tab._history.toPlainText())

    def test_enable_toggle_emits_start_then_stop(self):
        events = []
        self.tab.start_requested.connect(lambda: events.append("start"))
        self.tab.stop_requested.connect(lambda: events.append("stop"))
        self.tab._enable.setChecked(True)
        self.tab._enable.setChecked(False)
        self.assertEqual(events, ["start", "stop"])

    def test_regenerate_updates_token_in_instructions(self):
        before = self.tab._code_edits["Claude Code"].toPlainText()
        self.tab._on_regenerate()
        after = self.tab._code_edits["Claude Code"].toPlainText()
        self.assertNotEqual(before, after)
        self.assertIn(self.settings.mcp_token(), after)

    def test_two_pending_then_resolve_first_keeps_second(self):
        r1 = self.broker.submit("kill_process", {"pid": 1}, "Kill 1")
        self.broker.submit("kill_process", {"pid": 2}, "Kill 2")
        self.tab._resolve(r1, approved=True)
        self.assertEqual(self.tab._pending.rowCount(), 1)
        self.assertEqual(self.tab._pending.item(0, 1).text(), "Kill 2")


if __name__ == "__main__":
    unittest.main()
