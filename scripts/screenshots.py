from __future__ import annotations

import argparse
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

import demo_machine
from PySide6.QtCore import QItemSelectionModel, QSettings, QThreadPool
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSplitter, QTableView

if TYPE_CHECKING:
    from procman.window import MainWindow

ROOT = Path(__file__).resolve().parent.parent
SIZE = (1380, 862)
UI_FONT_STAND_INS = ["Open Sans", "Noto Sans"]
SELECTED_PROCESS = "9412"
REGISTRY_CATEGORY, REGISTRY_APP = 0, "Google Chrome"
OUTPUTS = [ROOT / "docs/screenshots", ROOT / "website/static/img/screenshots"]


def settle() -> None:
    QThreadPool.globalInstance().waitForDone(60_000)
    QTest.qWait(400)


def widen(table: QTableView, widths: dict[int, int]) -> None:
    for column, width in widths.items():
        table.setColumnWidth(column, width)


def select_process(window: MainWindow, pid: str) -> None:
    table = window._proc_tab._proc_table
    rows = table.model()
    for row in range(rows.rowCount()):
        index = rows.index(row, 0)
        if index.data() == pid:
            flags = QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
            table.selectionModel().setCurrentIndex(index, flags)
            return
    raise LookupError(pid)


def open_registry_app(window: MainWindow) -> None:
    registry = window._registry_tab
    registry._inner.setCurrentWidget(registry._explorer)
    tree = registry._explorer._tree
    category = tree.topLevelItem(REGISTRY_CATEGORY)
    category.setExpanded(True)
    apps = [category.child(i) for i in range(category.childCount())]
    tree.setCurrentItem(next(app for app in apps if app.text(0) == REGISTRY_APP))


def arrange(window: MainWindow) -> None:
    processes = window._proc_tab
    widen(processes._proc_table, {0: 76, 1: 170, 4: 80, 6: 190, 7: 190})
    processes.findChild(QSplitter).setSizes([440, 260])
    for table in (*processes.findChildren(QTableView), *window._conn_tab.findChildren(QTableView)):
        if table is not processes._proc_table:
            widen(table, {0: 80, 1: 170, 2: 260, 3: 260, 4: 140})
    widen(window._threat_tab._table, {1: 190, 5: 125, 6: 470})
    widen(window._disk_tab._table, {0: 190, 1: 400})
    widen(window._appdata_tab._table, {5: 130})
    widen(window._links_tab._table, {1: 190})
    select_process(window, SELECTED_PROCESS)
    open_registry_app(window)


def capture(folders: list[Path]) -> None:
    from procman import collector
    from procman.window import MainWindow

    collector.ProcessPoolExecutor = ThreadPoolExecutor
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    for family in ("Segoe UI Variable Text", "Segoe UI"):
        QFont.insertSubstitutions(family, UI_FONT_STAND_INS)

    window = MainWindow(interval_ms=1000)
    window.resize(*SIZE)
    window.show()
    settle()
    arrange(window)

    shots = [
        ("01-processes", window._proc_tab, "Dark"),
        ("02-connections", window._conn_tab, "Dark"),
        ("03-disk-cleanup", window._disk_tab, "Dark"),
        ("04-appdata", window._appdata_tab, "Dark"),
        ("05-registry", window._registry_tab, "Dark"),
        ("06-broken-links", window._links_tab, "Dark"),
        ("07-lilac-theme", window._proc_tab, "Lilac"),
        ("08-high-contrast", window._disk_tab, "High Contrast"),
        ("09-threats", window._threat_tab, "Dark"),
    ]
    for name, tab, theme in shots:
        window._apply_theme(theme)
        window._tabs.setCurrentWidget(tab)
        settle()
        picture = window.grab().toImage()
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
            if not picture.save(str(folder / f"{name}.png")):
                raise OSError(f"could not write {name}.png to {folder}")
    window.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render the documentation screenshots from the invented demo machine.")
    parser.add_argument("folders", nargs="*", type=Path, default=OUTPUTS)
    folders = parser.parse_args().folders

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    sys.path.insert(0, str(ROOT))
    demo_machine.install()
    with tempfile.TemporaryDirectory() as settings:
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, settings)
        capture(folders)


if __name__ == "__main__":
    main()
