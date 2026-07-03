"""Tests for procman.appdata_tab — column set and summary line (needs a
QApplication because the tab is a QWidget)."""
import unittest

from PySide6.QtWidgets import QApplication

from procman.appdata_tab import AppDataTab
from procman.scan_data import SEV_REVIEW, SEV_INFO


def setUpModule():
    if QApplication.instance() is None:
        setUpModule.app = QApplication([])


class ColumnsTests(unittest.TestCase):
    def setUp(self):
        self.tab = AppDataTab()

    def test_has_status_and_last_modified_columns(self):
        headers = [c.header for c in self.tab.columns()]
        self.assertIn("Status", headers)
        self.assertIn("Last modified", headers)

    def test_status_column_is_colored(self):
        status = next(c for c in self.tab.columns() if c.header == "Status")
        self.assertTrue(status.colored)

    def test_last_modified_sorts_by_mtime(self):
        col = next(c for c in self.tab.columns() if c.header == "Last modified")
        self.assertEqual(col.sort_key, "mtime")


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.tab = AppDataTab()

    def test_summary_counts_orphans(self):
        rows = [
            {"size_bytes": 10, "status": "Orphaned?", "severity": SEV_REVIEW},
            {"size_bytes": 20, "status": "Orphaned?", "severity": SEV_REVIEW},
            {"size_bytes": 30, "status": "OK", "severity": SEV_INFO},
        ]
        summary = self.tab.summary_text(rows)
        self.assertIn("2 possibly orphaned", summary)

    def test_summary_omits_orphan_clause_when_none(self):
        rows = [{"size_bytes": 30, "status": "OK", "severity": SEV_INFO}]
        self.assertNotIn("orphaned", self.tab.summary_text(rows).lower())


if __name__ == "__main__":
    unittest.main()
