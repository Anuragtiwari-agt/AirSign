"""AirSign System Tray controller with dynamic state icon, actions, and notifications."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from airsign.app.controller import AirSignController, LiveSnapshot
from airsign.core.enums import ProtectionState
from airsign.ui.theme import DANGER, SUCCESS, TEXT_SECONDARY, WARNING, make_tray_icon


class SystemTrayController:
    """Windows system tray integration reflecting real protection state."""

    def __init__(
        self,
        controller: AirSignController,
        *,
        on_open: Callable[[], None],
        on_exit: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        self._ctrl = controller
        self._on_open = on_open
        self._on_exit = on_exit
        self._last_dot_color: str = ""

        self._tray = QSystemTrayIcon(make_tray_icon(SUCCESS), parent)
        self._tray.setToolTip("AirSign — Privacy Shield")

        menu = QMenu()
        menu.setStyleSheet(
            """
            QMenu {
                background-color: #111C2E;
                color: #F2F6FC;
                border: 1px solid rgba(147, 164, 186, 55);
                border-radius: 8px;
                padding: 6px;
            }
            QMenu::item { padding: 7px 20px; border-radius: 6px; }
            QMenu::item:selected { background-color: rgba(85, 200, 255, 40); color: #55C8FF; }
            QMenu::separator { height: 1px; background: rgba(147, 164, 186, 35); margin: 4px 8px; }
            """
        )

        self._status_act = QAction("AirSign — Initializing", menu)
        self._status_act.setEnabled(False)
        menu.addAction(self._status_act)
        menu.addSeparator()

        open_act = QAction("Open AirSign", menu)
        open_act.triggered.connect(self._on_open)
        menu.addAction(open_act)

        self._toggle_prot_act = QAction("Protection: ON", menu)
        self._toggle_prot_act.triggered.connect(lambda: self._ctrl.set_protection_enabled(not self._ctrl.protection_enabled))
        menu.addAction(self._toggle_prot_act)

        self._pause_act = QAction("Pause Monitoring", menu)
        self._pause_act.triggered.connect(self._ctrl.toggle_pause)
        menu.addAction(self._pause_act)

        lock_act = QAction("Lock Windows Now", menu)
        lock_act.triggered.connect(self._ctrl.lock_now)
        menu.addAction(lock_act)

        menu.addSeparator()
        exit_act = QAction("Exit AirSign", menu)
        exit_act.triggered.connect(self._on_exit)
        menu.addAction(exit_act)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)

        self._ctrl.snapshotUpdated.connect(self._update_snapshot)
        self._ctrl.notificationEmitted.connect(self.show_notification)

    def show(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def show_notification(self, title: str, body: str) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable() and self._ctrl.config.general.notifications_enabled:
            self._tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, 3500)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick, QSystemTrayIcon.ActivationReason.Trigger):
            self._on_open()

    def _update_snapshot(self, s: LiveSnapshot) -> None:
        if s.state == ProtectionState.PROTECTION_ACTIVE:
            col = DANGER
            text = f"Protected ({s.reason.value})"
        elif s.state == ProtectionState.SUSPICIOUS:
            col = WARNING
            text = f"Suspicious (Risk {s.risk_score:.0f})"
        elif s.state == ProtectionState.ERROR:
            col = DANGER
            text = "Camera / Engine Error"
        elif s.state == ProtectionState.PAUSED:
            col = WARNING
            text = "Monitoring Paused"
        elif s.state == ProtectionState.IDLE:
            col = TEXT_SECONDARY
            text = "Protection OFF"
        else:
            col = SUCCESS
            text = f"Monitoring (Risk {s.risk_score:.0f})"

        if col != self._last_dot_color:
            self._last_dot_color = col
            self._tray.setIcon(make_tray_icon(col))
        self._tray.setToolTip(f"AirSign — {text}")
        self._status_act.setText(f"AirSign — {text}")
        self._toggle_prot_act.setText("Turn Protection OFF" if s.protection_enabled else "Turn Protection ON")
        self._pause_act.setText("Resume Monitoring" if s.state == ProtectionState.PAUSED else "Pause Monitoring")
