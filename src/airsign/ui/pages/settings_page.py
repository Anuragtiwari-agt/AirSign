"""General Settings page — startup, tray behavior, notifications, retention, and data folder."""

from __future__ import annotations

import os
import sys
from dataclasses import replace

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController
from airsign.core.paths import get_user_data_dir
from airsign.storage.config_store import AppConfig
from airsign.ui.widgets import GlassCard, ToggleSwitch


class SettingsPage(QWidget):
    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_values()
        self._ctrl.configChanged.connect(lambda _c: self._load_values())

    def _toggle_row(self, card: GlassCard, title: str, subtitle: str) -> ToggleSwitch:
        row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        lbl = QLabel(title, card)
        lbl.setStyleSheet("font-size: 13px; font-weight: 500;")
        sub = QLabel(subtitle, card)
        sub.setObjectName("muted")
        col.addWidget(lbl)
        col.addWidget(sub)
        sw = ToggleSwitch(parent=card)
        sw.setAccessibleName(title)
        row.addLayout(col, stretch=1)
        row.addWidget(sw)
        card.body().addLayout(row)
        return sw

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("scrollBody")
        root = QVBoxLayout(body)
        root.setContentsMargins(26, 22, 26, 26)
        root.setSpacing(16)

        t = QLabel("Settings", body)
        t.setObjectName("pageTitle")
        s = QLabel("Application behavior, tray integration, notifications, and local data retention", body)
        s.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(s)

        beh_card = GlassCard(body)
        bt = QLabel("Startup & Tray Behavior", beh_card)
        bt.setObjectName("sectionTitle")
        beh_card.body().addWidget(bt)

        self._auto_arm = self._toggle_row(beh_card, "Auto-arm protection on launch", "Start monitoring automatically when AirSign opens.")
        self._min_tray = self._toggle_row(beh_card, "Minimize to system tray on close", "Keep AirSign protecting in the background when closing the window.")
        self._notifs = self._toggle_row(beh_card, "Tray notifications", "Show informative alerts for threats, camera disconnects, and hotkeys.")
        self._startup = self._toggle_row(beh_card, "Launch at Windows sign-in", "Adds an HKCU Run entry (no Administrator rights required).")
        root.addWidget(beh_card)

        data_card = GlassCard(body)
        dt = QLabel("Local Data & Storage", data_card)
        dt.setObjectName("sectionTitle")
        data_card.body().addWidget(dt)

        ret_row = QHBoxLayout()
        ret_row.addWidget(QLabel("Activity History Retention", data_card))
        self._ret_combo = QComboBox(data_card)
        for label, days in (("7 days", 7), ("30 days (Default)", 30), ("90 days", 90), ("365 days", 365), ("Keep forever", 0)):
            self._ret_combo.addItem(label, days)
        ret_row.addWidget(self._ret_combo, stretch=1)
        data_card.body().addLayout(ret_row)

        path_lbl = QLabel(f"Data directory: {get_user_data_dir()}", data_card)
        path_lbl.setObjectName("muted")
        path_lbl.setWordWrap(True)
        data_card.body().addWidget(path_lbl)

        btns = QHBoxLayout()
        open_btn = QPushButton("Open Data Folder", data_card)
        open_btn.setObjectName("secondaryBtn")
        open_btn.clicked.connect(self._open_data_folder)
        reset_btn = QPushButton("Reset All Settings to Default", data_card)
        reset_btn.setObjectName("dangerBtn")
        reset_btn.clicked.connect(self._reset_defaults)
        btns.addWidget(open_btn)
        btns.addWidget(reset_btn)
        btns.addStretch()
        data_card.body().addLayout(btns)
        root.addWidget(data_card)

        save_row = QHBoxLayout()
        self._status = QLabel("", body)
        self._status.setObjectName("muted")
        save_btn = QPushButton("Apply & Save Settings", body)
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._save)
        save_row.addWidget(self._status)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        root.addLayout(save_row)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)

    def _load_values(self) -> None:
        g = self._ctrl.config.general
        self._auto_arm.setChecked(g.auto_arm_on_startup)
        self._min_tray.setChecked(g.minimize_to_tray_on_close)
        self._notifs.setChecked(g.notifications_enabled)
        self._startup.setChecked(g.launch_at_startup)
        for i in range(self._ret_combo.count()):
            if self._ret_combo.itemData(i) == g.retention_days:
                self._ret_combo.setCurrentIndex(i)
                break

    def _open_data_folder(self) -> None:
        folder = str(get_user_data_dir())
        if sys.platform == "win32":
            os.startfile(folder)  # type: ignore[attr-defined]

    def _reset_defaults(self) -> None:
        ans = QMessageBox.question(
            self,
            "Reset Settings",
            "Restore all AirSign settings to safe defaults?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._ctrl.apply_config(AppConfig(), reregister_hotkeys=True)
            self._status.setText("Defaults restored.")

    def _save(self) -> None:
        cfg = self._ctrl.config
        new_gen = replace(
            cfg.general,
            auto_arm_on_startup=self._auto_arm.isChecked(),
            minimize_to_tray_on_close=self._min_tray.isChecked(),
            notifications_enabled=self._notifs.isChecked(),
            launch_at_startup=self._startup.isChecked(),
            retention_days=int(self._ret_combo.currentData()),
        )
        self._ctrl.apply_config(replace(cfg, general=new_gen))
        self._status.setText("Settings saved.")
