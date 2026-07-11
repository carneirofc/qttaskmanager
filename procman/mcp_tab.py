"""MCP tab — server controls, client setup instructions and the approvals queue.

This is the single self-contained panel for the local MCP server: toggle it on,
see the endpoint + token, copy ready-to-use setup snippets for each client, and
approve/deny the operations an MCP client requests (human-in-the-loop).

The tab does not own the uvicorn server — it emits intent signals
(``start_requested`` / ``stop_requested`` / ``restart_requested``) that the main
window connects to the :class:`McpServerManager`, and it reflects server state
via :meth:`set_running`.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QCheckBox, QSpinBox,
    QPushButton, QLineEdit, QTabWidget, QTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QApplication, QGroupBox, QPlainTextEdit,
)

from .mcp_instructions import client_instructions
from .mcp_approvals import ApprovalRequest

_MONO = "Consolas, 'Cascadia Mono', 'Courier New', monospace"
_MONO_FAMILY = _MONO.split(",")[0]


class McpTab(QWidget):
    start_requested = Signal()
    stop_requested = Signal()
    restart_requested = Signal()

    def __init__(self, settings, broker, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._broker = broker
        self._code_edits: dict[str, QTextEdit] = {}
        self._note_labels: dict[str, QLabel] = {}
        self._pending_rows: dict[str, int] = {}   # request_id → table row
        self._mono_font = QFont(_MONO_FAMILY)     # one shared font for all mono fields

        self._build_ui()
        self._refresh_endpoint()
        self._refresh_instructions()

        broker.request_added.connect(self._on_request_added)
        broker.request_resolved.connect(self._on_request_resolved)

    # ── construction ───────────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 8)
        root.setSpacing(10)

        banner = QLabel(
            "🛈  Local MCP server — binds to 127.0.0.1 only, protected by a bearer "
            "token, and OFF by default. Data tools are read-only. Operations "
            "(kill / cleanup) require your explicit approval below and are "
            "currently mocked (no-op)."
        )
        banner.setObjectName("scanBanner")
        banner.setWordWrap(True)
        root.addWidget(banner)

        root.addWidget(self._build_controls())
        root.addWidget(self._build_instructions(), 1)
        root.addWidget(self._build_approvals(), 1)

    @staticmethod
    def _form_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        return label

    def _build_controls(self) -> QGroupBox:
        box = QGroupBox("Server")
        outer = QVBoxLayout(box)
        outer.setSpacing(10)

        # Header row: enable toggle on the left, live status on the right.
        header = QHBoxLayout()
        self._enable = QCheckBox("Enable server")
        self._enable.setChecked(self._settings.mcp_enabled())
        self._enable.setCursor(Qt.PointingHandCursor)
        self._enable.toggled.connect(self._on_enable_toggled)
        header.addWidget(self._enable)
        header.addStretch(1)
        self._status = QLabel()
        self._status.setToolTip("Whether the MCP server is currently listening")
        header.addWidget(self._status)
        outer.addLayout(header)

        # Aligned form: labels in column 0, controls stretch across column 1.
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)

        # Port
        form.addWidget(self._form_label("Port"), 0, 0)
        self._port = QSpinBox()
        self._port.setRange(1024, 65535)
        self._port.setValue(self._settings.mcp_port())
        self._port.setFixedWidth(110)
        self._port.editingFinished.connect(self._on_port_changed)
        port_row = QHBoxLayout()
        port_row.addWidget(self._port)
        port_row.addStretch(1)
        form.addLayout(port_row, 0, 1)

        # Endpoint
        form.addWidget(self._form_label("Endpoint"), 1, 0)
        self._endpoint = QLineEdit()
        self._endpoint.setReadOnly(True)
        self._endpoint.setFont(self._mono_font)
        ep_row = QHBoxLayout()
        ep_row.addWidget(self._endpoint, 1)
        ep_row.addWidget(self._copy_button(lambda: self._endpoint.text()))
        form.addLayout(ep_row, 1, 1)

        # Token
        form.addWidget(self._form_label("Token"), 2, 0)
        self._token = QLineEdit()
        self._token.setReadOnly(True)
        self._token.setEchoMode(QLineEdit.Password)
        self._token.setFont(self._mono_font)
        self._token.setText(self._settings.mcp_token())
        self._show_token = QCheckBox("Show")
        self._show_token.setCursor(Qt.PointingHandCursor)
        self._show_token.toggled.connect(
            lambda on: self._token.setEchoMode(
                QLineEdit.Normal if on else QLineEdit.Password)
        )
        regen = QPushButton("Regenerate")
        regen.setCursor(Qt.PointingHandCursor)
        regen.setToolTip("Issue a new token (clients must be reconfigured)")
        regen.clicked.connect(self._on_regenerate)
        tok_row = QHBoxLayout()
        tok_row.addWidget(self._token, 1)
        tok_row.addWidget(self._show_token)
        tok_row.addWidget(self._copy_button(lambda: self._settings.mcp_token()))
        tok_row.addWidget(regen)
        form.addLayout(tok_row, 2, 1)

        outer.addLayout(form)
        self.set_running(False)
        return box

    def _copy_button(self, getter) -> QPushButton:
        btn = QPushButton("Copy")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: QApplication.clipboard().setText(getter()))
        return btn

    def _build_instructions(self) -> QGroupBox:
        box = QGroupBox("Client setup")
        outer = QVBoxLayout(box)
        self._inner = QTabWidget()
        outer.addWidget(self._inner)

        for label in client_instructions(self._endpoint_url(), "").keys():
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(8, 8, 8, 8)
            note = QLabel()
            note.setObjectName(f"note_{label}")
            note.setWordWrap(True)
            note.setStyleSheet("color: #888;")
            code = QTextEdit()
            code.setReadOnly(True)
            code.setFont(self._mono_font)
            code.setLineWrapMode(QTextEdit.NoWrap)
            self._code_edits[label] = code
            copy = self._copy_button(lambda _c=code: _c.toPlainText())
            copy.setText("Copy configuration")
            lay.addWidget(note)
            lay.addWidget(code, 1)
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(copy)
            lay.addLayout(row)
            self._note_labels[label] = note
            self._inner.addTab(page, label)
        return box

    def _build_approvals(self) -> QGroupBox:
        box = QGroupBox("Operation approvals (human-in-the-loop)")
        lay = QVBoxLayout(box)

        self._pending = QTableWidget(0, 4)
        self._pending.setHorizontalHeaderLabels(["Operation", "Details", "", ""])
        hdr = self._pending.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self._pending.verticalHeader().setVisible(False)
        self._pending.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self._pending, 1)

        lay.addWidget(QLabel("History"))
        self._history = QPlainTextEdit()
        self._history.setReadOnly(True)
        self._history.setMaximumHeight(110)
        self._history.setPlaceholderText("Resolved requests appear here.")
        lay.addWidget(self._history)
        return box

    # ── endpoint / instructions ────────────────────────────────────────────────
    def _endpoint_url(self) -> str:
        return f"http://127.0.0.1:{self._port.value()}/mcp"

    def _refresh_endpoint(self) -> None:
        self._endpoint.setText(self._endpoint_url())

    def _refresh_instructions(self) -> None:
        blocks = client_instructions(self._endpoint_url(), self._settings.mcp_token())
        for label, block in blocks.items():
            self._code_edits[label].setPlainText(block["code"])
            self._note_labels[label].setText(block["note"])

    # ── control handlers ───────────────────────────────────────────────────────
    def _on_enable_toggled(self, checked: bool) -> None:
        self._settings.set_mcp_enabled(checked)
        self._settings.sync()
        self.start_requested.emit() if checked else self.stop_requested.emit()

    def _on_port_changed(self) -> None:
        port = self._port.value()
        if port == self._settings.mcp_port():
            return
        self._settings.set_mcp_port(port)
        self._settings.sync()
        self._refresh_endpoint()
        self._refresh_instructions()
        if self._enable.isChecked():
            self.restart_requested.emit()

    def _on_regenerate(self) -> None:
        self._settings.regenerate_mcp_token()
        self._settings.sync()
        self._token.setText(self._settings.mcp_token())
        self._refresh_instructions()
        if self._enable.isChecked():
            self.restart_requested.emit()

    # ── server state ───────────────────────────────────────────────────────────
    @Slot(bool)
    def set_running(self, running: bool) -> None:
        if running:
            self._status.setText("● Listening")
            self._status.setStyleSheet("color: #3fb950; font-weight: 600;")
        else:
            self._status.setText("○ Stopped")
            self._status.setStyleSheet("color: #888; font-weight: 600;")
        # Keep the checkbox in sync without re-emitting.
        if self._enable.isChecked() != running:
            self._enable.blockSignals(True)
            self._enable.setChecked(running)
            self._enable.blockSignals(False)

    # ── approvals ──────────────────────────────────────────────────────────────
    @Slot(object)
    def _on_request_added(self, req: ApprovalRequest) -> None:
        row = self._pending.rowCount()
        self._pending.insertRow(row)
        self._pending.setItem(row, 0, QTableWidgetItem(req.kind))
        self._pending.setItem(row, 1, QTableWidgetItem(req.summary))

        approve = QPushButton("Approve")
        approve.setCursor(Qt.PointingHandCursor)
        approve.clicked.connect(lambda _=False, rid=req.id: self._resolve(rid, True))
        deny = QPushButton("Deny")
        deny.setCursor(Qt.PointingHandCursor)
        deny.clicked.connect(lambda _=False, rid=req.id: self._resolve(rid, False))
        self._pending.setCellWidget(row, 2, approve)
        self._pending.setCellWidget(row, 3, deny)
        self._pending_rows[req.id] = row

    def _resolve(self, request_id: str, approved: bool) -> None:
        # Delegate to the broker; UI update happens in _on_request_resolved.
        self._broker.resolve(request_id, approved)

    @Slot(object)
    def _on_request_resolved(self, req: ApprovalRequest) -> None:
        row = self._pending_rows.pop(req.id, None)
        if row is not None:
            self._pending.removeRow(row)
            # Row indices after the removed one shift up by one.
            self._pending_rows = {
                rid: (r - 1 if r > row else r)
                for rid, r in self._pending_rows.items()
            }
        stamp = time.strftime("%H:%M:%S")
        self._history.appendPlainText(
            f"[{stamp}] {req.status.upper()} — {req.summary}"
            + (f"  →  {req.result}" if req.result else "")
        )
