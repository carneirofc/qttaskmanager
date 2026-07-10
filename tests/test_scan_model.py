"""Tests for procman.scan_model — numeric-aware sorting via the proxy.

Needs a QApplication because QSortFilterProxyModel drives the sort. The key
regression: integers straddling the 32-bit boundary (byte sizes routinely do)
must order correctly, which Qt's default QVariant comparison gets wrong.
"""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from procman.scan_model import ScanTableModel, ScanFilter, ColumnSpec


def setUpModule():
    if QApplication.instance() is None:
        setUpModule.app = QApplication([])


COLUMNS = [
    ColumnSpec("Location", "name"),
    ColumnSpec("Size", "size_h", align="R", sort_key="size_bytes"),
]


def _row(name: str, size: int) -> dict:
    return {"name": name, "size_h": f"{size} B", "size_bytes": size, "severity": "ok"}


class NumericSortTests(unittest.TestCase):
    def setUp(self):
        self.model = ScanTableModel(COLUMNS)
        self.proxy = ScanFilter()
        self.proxy.setSourceModel(self.model)

    def _order(self) -> list[str]:
        return [
            self.model.row_at(self.proxy.mapToSource(self.proxy.index(r, 0)).row())["name"]
            for r in range(self.proxy.rowCount())
        ]

    def test_size_sorts_across_32bit_boundary_descending(self):
        # 'small' fits in 32 bits; the others exceed 2**31 — the case Qt's
        # default QVariant '<' mis-orders, pinning 'small' at the top.
        self.model.load([
            _row("small", 2048),
            _row("big", 24_051_816_857),
            _row("mid", 11_166_914_969),
        ])
        self.proxy.sort(1, Qt.DescendingOrder)
        self.assertEqual(self._order(), ["big", "mid", "small"])

    def test_size_sorts_ascending(self):
        self.model.load([
            _row("big", 24_051_816_857),
            _row("small", 2048),
            _row("mid", 11_166_914_969),
        ])
        self.proxy.sort(1, Qt.AscendingOrder)
        self.assertEqual(self._order(), ["small", "mid", "big"])

    def test_text_column_sorts_case_insensitively(self):
        self.model.load([_row("Zeta", 1), _row("alpha", 2), _row("Mid", 3)])
        self.proxy.sort(0, Qt.AscendingOrder)
        self.assertEqual(self._order(), ["alpha", "Mid", "Zeta"])


if __name__ == "__main__":
    unittest.main()
