"""Page 6 — App Guard (per-application profiles, sensitivity, active app status)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.protection.app_guard import AppProfile
from airsign.ui.v2.theme_v2 import ACCENT, TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class AppGuardPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(PageHeaderV2("App Guard", "Per-application privacy sensitivity & exclusion rules (uses AirSign's overlay — never pauses/kills apps)."))

        status_card = CardV2(self, padding=14)
        self._active_lbl = QLabel("Foreground Application: detecting...", status_card)
        self._active_lbl.setStyleSheet(f"color: {ACCENT}; font-weight: 600;")
        status_card.body().addWidget(self._active_lbl)
        lay.addWidget(status_card)

        add_card = CardV2(self, padding=14)
        row = QHBoxLayout()
        self._proc_edit = QLineEdit(add_card)
        self._proc_edit.setPlaceholderText("e.g. code.exe or chrome.exe")
        self._mode_combo = QComboBox(add_card)
        self._mode_combo.addItems(["strict", "protect", "normal", "exclude"])
        self._mult_spin = QDoubleSpinBox(add_card)
        self._mult_spin.setRange(0.0, 2.0)
        self._mult_spin.setSingleStep(0.1)
        self._mult_spin.setValue(1.25)
        add_btn = QPushButton("Add / Update", add_card)
        add_btn.setObjectName("v2PrimaryBtn")
        add_btn.clicked.connect(self._add_rule)
        rm_btn = QPushButton("Remove Selected", add_card)
        rm_btn.setObjectName("v2DangerBtn")
        rm_btn.clicked.connect(self._remove_selected)
        row.addWidget(self._proc_edit, stretch=2)
        row.addWidget(self._mode_combo)
        row.addWidget(QLabel("Sensitivity ×", add_card))
        row.addWidget(self._mult_spin)
        row.addWidget(add_btn)
        row.addWidget(rm_btn)
        add_card.body().addLayout(row)
        lay.addWidget(add_card)

        tbl_card = CardV2(self, padding=14)
        self._table = QTableWidget(0, 4, tbl_card)
        self._table.setHorizontalHeaderLabels(["Process", "Profile Mode", "Sensitivity ×", "Notes"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        tbl_card.body().addWidget(self._table, stretch=1)
        note = QLabel("Honest note: Windows has no universal API to blur or pause arbitrary third-party apps; App Guard tunes AirSign's overlay and risk sensitivity safely.", tbl_card)
        note.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        note.setWordWrap(True)
        tbl_card.body().addWidget(note)
        lay.addWidget(tbl_card, stretch=1)

        self._refresh()
        self._ctrl.telemetry_updated.connect(lambda d: self._active_lbl.setText(f"Foreground Application: {d['active_app']}"))

    def _refresh(self) -> None:
        profs = self._ctrl.app_guard.list_profiles()
        self._table.setRowCount(len(profs))
        for r, p in enumerate(profs):
            self._table.setItem(r, 0, QTableWidgetItem(p.process_name))
            self._table.setItem(r, 1, QTableWidgetItem(p.mode.upper()))
            self._table.setItem(r, 2, QTableWidgetItem(f"{p.sensitivity_multiplier:.2f}"))
            self._table.setItem(r, 3, QTableWidgetItem(p.notes))

    def _add_rule(self) -> None:
        proc = self._proc_edit.text().strip()
        if not proc:
            return
        mode = self._mode_combo.currentText()
        mult = 0.0 if mode == "exclude" else self._mult_spin.value()
        self._ctrl.upsert_app_profile(AppProfile(proc, mode=mode, sensitivity_multiplier=mult, notes="User rule"))
        self._proc_edit.clear()
        self._refresh()

    def _remove_selected(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        item = self._table.item(row, 0)
        if item is not None:
            self._ctrl.remove_app_profile(item.text())
            self._refresh()
