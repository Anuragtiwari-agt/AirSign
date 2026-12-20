"""Page 9 — Activity Center (SQLite event timeline, filters, CSV export & Clear History)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class ActivityCenterPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        hdr = PageHeaderV2("Activity Center", "Minimal-metadata SQLite timeline — zero images or window titles are ever stored.")
        exp_btn = QPushButton("Export CSV", self)
        exp_btn.setObjectName("v2SecondaryBtn")
        exp_btn.clicked.connect(self._export_csv)
        clr_btn = QPushButton("Clear History", self)
        clr_btn.setObjectName("v2DangerBtn")
        clr_btn.clicked.connect(self._ctrl.clear_activity)
        hdr.actions().addWidget(exp_btn)
        hdr.actions().addWidget(clr_btn)
        lay.addWidget(hdr)

        flt = CardV2(self, padding=12)
        fr = QHBoxLayout()
        self._search = QLineEdit(flt)
        self._search.setPlaceholderText("Search event descriptions...")
        self._cat = QComboBox(flt)
        self._cat.addItems(["ALL", "SECURITY", "SYSTEM", "GESTURE", "CALIBRATION", "CONFIG"])
        self._threat = QComboBox(flt)
        self._threat.addItems(["ALL", "INFO", "LOW", "ELEVATED", "HIGH", "CRITICAL"])
        for w in (self._search, self._cat, self._threat):
            fr.addWidget(w)
        self._search.textChanged.connect(self._refresh)
        self._cat.currentTextChanged.connect(self._refresh)
        self._threat.currentTextChanged.connect(self._refresh)
        flt.body().addLayout(fr)
        lay.addWidget(flt)

        tbl_card = CardV2(self, padding=12)
        self._table = QTableWidget(0, 5, tbl_card)
        self._table.setHorizontalHeaderLabels(["Timestamp", "Category", "Threat", "Action", "Description"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        tbl_card.body().addWidget(self._table, stretch=1)
        lay.addWidget(tbl_card, stretch=1)

        self._ctrl.activity_changed.connect(self._refresh)
        self._refresh()

    def _refresh(self) -> None:
        events = self._ctrl.query_activity(
            category=self._cat.currentText(),
            threat_level=self._threat.currentText(),
            search=self._search.text(),
            limit=250,
        )
        self._table.setRowCount(len(events))
        for r, ev in enumerate(events):
            ts = datetime.fromtimestamp(ev.ts_utc_ms / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
            self._table.setItem(r, 0, QTableWidgetItem(ts))
            self._table.setItem(r, 1, QTableWidgetItem(ev.category))
            self._table.setItem(r, 2, QTableWidgetItem(ev.threat_level))
            self._table.setItem(r, 3, QTableWidgetItem(ev.action))
            self._table.setItem(r, 4, QTableWidgetItem(ev.description))

    def _export_csv(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(self, "Export Activity CSV", "airsign_activity.csv", "CSV Files (*.csv)")
        if dest:
            self._ctrl.export_activity_csv(Path(dest))
