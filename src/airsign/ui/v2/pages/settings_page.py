"""Page 12 — General Settings (startup, tray, notifications, Quick Shield & data folder)."""

from __future__ import annotations

import os
from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2
from airsign.windows.startup import is_startup_enabled


class SettingsPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(PageHeaderV2("Settings", "Startup behavior, system tray, notifications, and local data directory."))

        card = CardV2(self, padding=18)
        self._chk_startup = QCheckBox("Launch AirSign automatically at Windows sign-in (HKCU opt-in)", card)
        self._chk_startup.setChecked(is_startup_enabled())
        self._chk_startup.toggled.connect(lambda v: self._ctrl.set_general_prefs(startup_enabled=v))

        self._chk_tray = QCheckBox("Minimize to System Tray when closing window", card)
        self._chk_tray.setChecked(self._ctrl.minimize_to_tray)
        self._chk_tray.toggled.connect(lambda v: self._ctrl.set_general_prefs(minimize_to_tray=v))

        self._chk_autoarm = QCheckBox("Auto-arm protection monitoring on startup", card)
        self._chk_autoarm.setChecked(self._ctrl.auto_arm)
        self._chk_autoarm.toggled.connect(lambda v: self._ctrl.set_general_prefs(auto_arm=v))

        self._chk_notif = QCheckBox("Show desktop tray notifications for alerts & errors", card)
        self._chk_notif.setChecked(self._ctrl.automation.permissions.allow_notifications)
        self._chk_notif.toggled.connect(
            lambda v: self._ctrl.set_permissions(replace(self._ctrl.automation.permissions, allow_notifications=v))
        )

        for w in (self._chk_startup, self._chk_tray, self._chk_autoarm, self._chk_notif):
            card.body().addWidget(w)
        lay.addWidget(card)

        data_card = CardV2(self, padding=18)
        path_lbl = QLabel(f"Local Data Directory: {self._ctrl.data_dir}", data_card)
        path_lbl.setStyleSheet(f"color: {TEXT_SECONDARY};")
        path_lbl.setWordWrap(True)
        data_card.body().addWidget(path_lbl)
        row = QHBoxLayout()
        open_btn = QPushButton("Open Data Folder", data_card)
        open_btn.setObjectName("v2SecondaryBtn")
        open_btn.clicked.connect(self._open_data_dir)
        qs_btn = QPushButton("Toggle Quick Shield Pill", data_card)
        qs_btn.setObjectName("v2PrimaryBtn")
        qs_btn.clicked.connect(lambda: self._ctrl.toggle_quick_shield())
        row.addWidget(open_btn)
        row.addWidget(qs_btn)
        row.addStretch()
        data_card.body().addLayout(row)
        lay.addWidget(data_card)
        lay.addStretch()

    def _open_data_dir(self) -> None:
        if os.name == "nt":
            os.startfile(str(self._ctrl.data_dir))  # type: ignore[attr-defined]
