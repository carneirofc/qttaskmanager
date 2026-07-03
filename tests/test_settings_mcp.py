"""Tests for the MCP-related settings on AppSettings.

Uses an isolated INI-backed QSettings so the real HKCU registry is untouched.
"""
import os
import tempfile
import unittest

from PySide6.QtCore import QSettings

from procman.settings import AppSettings


def _isolated_settings() -> QSettings:
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    return QSettings(path, QSettings.IniFormat)


class McpSettingsTests(unittest.TestCase):
    def setUp(self):
        self.s = AppSettings(settings=_isolated_settings())

    def test_enabled_defaults_false(self):
        self.assertFalse(self.s.mcp_enabled())

    def test_enabled_roundtrip(self):
        self.s.set_mcp_enabled(True)
        self.assertTrue(self.s.mcp_enabled())
        self.s.set_mcp_enabled(False)
        self.assertFalse(self.s.mcp_enabled())

    def test_port_default_8765(self):
        self.assertEqual(self.s.mcp_port(), 8765)

    def test_port_roundtrip(self):
        self.s.set_mcp_port(9000)
        self.assertEqual(self.s.mcp_port(), 9000)

    def test_port_out_of_range_falls_back(self):
        self.s.set_mcp_port(80)       # below 1024
        self.assertEqual(self.s.mcp_port(), 8765)
        self.s.set_mcp_port(70000)    # above 65535
        self.assertEqual(self.s.mcp_port(), 8765)

    def test_token_generated_once_and_stable(self):
        t1 = self.s.mcp_token()
        self.assertTrue(t1)
        self.assertGreaterEqual(len(t1), 20)
        self.assertEqual(self.s.mcp_token(), t1)  # stable across calls

    def test_regenerate_changes_token(self):
        t1 = self.s.mcp_token()
        t2 = self.s.regenerate_mcp_token()
        self.assertNotEqual(t1, t2)
        self.assertEqual(self.s.mcp_token(), t2)


if __name__ == "__main__":
    unittest.main()
