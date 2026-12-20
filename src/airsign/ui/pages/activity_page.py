"""Activity Screen — chronological SQLite minimal-metadata event timeline with filters & export."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController
from airsign.ui.theme import ACCENT, DANGER, SUCCESS, WARNING
from airsign.ui.widgets import GlassCard


class ActivityPage(QWidget):
    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._ctrl.activityUpdated.connect(self.refresh)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t = QLabel("Activity Timeline", self)
        t.setObjectName("pageTitle")
        s = QLabel("Minimal local event metadata only — webcam frames are never stored", self)
        s.setObjectName("pageSubtitle")
        t_col.addWidget(t)
        t_col.addWidget(s)
        hdr.addLayout(t_col)
        hdr.addStretch()

        exp_btn = QPushButton("Export CSV", self)
        exp_btn.setObjectName("secondaryBtn")
        exp_btn.clicked.connect(self._export_csv)
        clr_btn = QPushButton("Clear History", self)
        clr_btn.setObjectName("dangerBtn")
        clr_btn.clicked.connect(self._clear_history)
        hdr.addWidget(exp_btn)
        hdr.addWidget(clr_btn)
        root.addLayout(hdr)

        # Filter bar
        flt_card = GlassCard(self, padding=12)
        f_row = QHBoxLayout()
        self._search = QLineEdit(flt_card)
        self._search.setPlaceholderText("Search event descriptions...")
        self._search.textChanged.connect(self.refresh)

        self._cat_combo = QComboBox(flt_card)
        for cat in ("ALL", "SECURITY", "GESTURE", "CALIBRATION", "SYSTEM", "CONFIG"):
            self._cat_combo.addItem(f"Category: {cat}", cat)
        self._cat_combo.currentIndexChanged.connect(self.refresh)

        self._lvl_combo = QComboBox(flt_card)
        for lvl in ("ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"):
            self._lvl_combo.addItem(f"Level: {lvl}", lvl)
        self._lvl_combo.currentIndexChanged.connect(self.refresh)

        ref_btn = QPushButton("Refresh", flt_card)
        ref_btn.setObjectName("secondaryBtn")
        ref_btn.clicked.connect(self.refresh)

        f_row.addWidget(self._search, stretch=1)
        f_row.addWidget(self._cat_combo)
        f_row.addWidget(self._lvl_combo)
        f_row.addWidget(ref_btn)
        flt_card.body().addLayout(f_row)
        root.addWidget(flt_card)

        # Timeline table
        tbl_card = GlassCard(self, padding=12)
        self._table = QTableWidget(0, 5, tbl_card)
        self._table.setHorizontalHeaderLabels(["Timestamp", "Category", "Threat Level", "Action", "Description"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 155)
        self._table.setColumnWidth(3, 130)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(False)
        tbl_card.body().addWidget(self._table, stretch=1)

        self._empty_lbl = QLabel("No matching activity records.", tbl_card)
        self._empty_lbl.setObjectName("muted")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setVisible(False)
        tbl_card.body().addWidget(self._empty_lbl)

        root.addWidget(tbl_card, stretch=1)

    def refresh(self) -> None:
        events = self._ctrl.repo.query(
            category=self._cat_combo.currentData(),
            threat_level=self._lvl_combo.currentData(),
            search=self._search.text(),
            limit=250,
        )
        self._table.setRowCount(len(events))
        self._empty_lbl.setVisible(len(events) == 0)

        colors = {"CRITICAL": DANGER, "HIGH": DANGER, "MEDIUM": WARNING, "LOW": ACCENT, "INFO": SUCCESS}
        for row_idx, ev in enumerate(events):
            ts_str = datetime.fromtimestamp(ev.ts_utc_ms / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
            self._table.setItem(row_idx, 0, QTableWidgetItem(ts_str))
            self._table.setItem(row_idx, 1, QTableWidgetItem(ev.category))
            lvl_item = QTableWidgetItem(ev.threat_level)
            lvl_item.setForeground(QColor(colors.get(ev.threat_level, "#F2F6FC")))
            self._table.setItem(row_idx, 2, lvl_item)
            self._table.setItem(row_idx, 3, QTableWidgetItem(ev.action))
            self._table.setItem(row_idx, 4, QTableWidgetItem(ev.description))

    def _export_csv(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(self, "Export Activity History", str(Path.home() / "airsign_activity.csv"), "CSV Files (*.csv)")
        if not dest:
            return
        count = self._ctrl.repo.export_csv(Path(dest))
        QMessageBox.information(self, "Export Complete", f"Exported {count} event metadata record(s) to:\n{dest}")

    def _clear_history(self) -> None:
        ans = QMessageBox.question(
            self,
            "Clear Activity History",
            "Delete all locally stored activity records? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._ctrl.repo.clear_all()
            self.refresh()
