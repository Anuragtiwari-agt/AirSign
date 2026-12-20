"""AirSign 2.0 commercial Windows 11 Fluent dark glassmorphism desktop shell."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import RiskTier
from airsign.ui.v2.pages.about_page import AboutPageV2
from airsign.ui.v2.pages.activity_center_page import ActivityCenterPageV2
from airsign.ui.v2.pages.app_guard_page import AppGuardPageV2
from airsign.ui.v2.pages.automation_page import AutomationPageV2
from airsign.ui.v2.pages.detection_engine_page import DetectionEnginePageV2
from airsign.ui.v2.pages.gesture_studio_page import GestureStudioPageV2
from airsign.ui.v2.pages.live_monitor_page import LiveMonitorPageV2
from airsign.ui.v2.pages.overview_page import OverviewPageV2
from airsign.ui.v2.pages.performance_page import PerformancePageV2
from airsign.ui.v2.pages.privacy_center_page import PrivacyCenterPageV2
from airsign.ui.v2.pages.privacy_radar_page import PrivacyRadarPageV2
from airsign.ui.v2.pages.protection_center_page import ProtectionCenterPageV2
from airsign.ui.v2.pages.settings_page import SettingsPageV2
from airsign.ui.v2.theme_v2 import (
    ACCENT,
    DANGER,
    SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    build_v2_stylesheet,
    make_brand_icon,
    make_tray_icon,
    make_v2_icon,
    render_svg_pixmap,
    shutter_frame_svg,
)
from airsign.ui.v2.widgets_v2 import tier_color
from airsign.windows.dwm import apply_windows_styling

_NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "MONITOR",
        (
            ("overview", "Overview", "overview"),
            ("live", "Live Monitor", "live"),
            ("radar", "Privacy Radar", "radar"),
        ),
    ),
    (
        "CONFIGURE",
        (
            ("detection", "Detection Engine", "detection"),
            ("protection", "Protection Center", "protection"),
            ("appguard", "App Guard", "appguard"),
            ("gestures", "Gesture Studio", "gestures"),
            ("automation", "Automation", "automation"),
        ),
    ),
    (
        "INSIGHTS",
        (
            ("activity", "Activity Center", "activity"),
            ("performance", "Performance", "performance"),
            ("privacy", "Privacy Center", "privacy"),
        ),
    ),
    (
        "SYSTEM",
        (
            ("settings", "Settings", "settings"),
            ("about", "About", "about"),
        ),
    ),
)


class AirSignV2MainWindow(QMainWindow):
    """Main desktop shell hosting all 13 AirSign 2.0 views and the System Tray."""

    def __init__(self, controller: AirSignV2Controller) -> None:
        super().__init__()
        self._ctrl = controller
        self._force_quit = False
        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_indices: dict[str, int] = {}

        self.setWindowTitle("AirSign 2.0 — Webcam Privacy Shield")
        self.setWindowIcon(make_brand_icon())
        self.resize(1260, 800)
        self.setMinimumSize(1020, 660)
        self.setStyleSheet(build_v2_stylesheet())

        self._build_shell()
        self._build_tray()
        self._connect_signals()
        self.navigate_to("overview")

        if sys.platform == "win32":
            apply_windows_styling(int(self.winId()))

    def _build_shell(self) -> None:
        root = QWidget(self)
        root.setObjectName("v2Root")
        self.setCentralWidget(root)
        hlay = QHBoxLayout(root)
        hlay.setContentsMargins(0, 0, 0, 0)
        hlay.setSpacing(0)

        # --- Sidebar (236px) ---
        sidebar = QFrame(root)
        sidebar.setObjectName("v2Sidebar")
        sidebar.setFixedWidth(246)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(10, 14, 10, 12)
        sb_lay.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 2, 8, 12)
        logo = QLabel(sidebar)
        logo.setPixmap(render_svg_pixmap(shutter_frame_svg(), 28))
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        bt = QLabel("AirSign", sidebar)
        bt.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        bv = QLabel("v2.0.0 • Privacy Shield", sidebar)
        bv.setStyleSheet(f"font-size: 10px; color: {ACCENT}; font-weight: 600;")
        title_col.addWidget(bt)
        title_col.addWidget(bv)
        brand_row.addWidget(logo)
        brand_row.addLayout(title_col, stretch=1)
        sb_lay.addLayout(brand_row)

        nav_scroll = QScrollArea(sidebar)
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_host = QWidget()
        nav_host.setObjectName("v2NavHost")
        nav_lay = QVBoxLayout(nav_host)
        nav_lay.setContentsMargins(0, 0, 0, 0)
        nav_lay.setSpacing(2)
        for section, items in _NAV_GROUPS:
            sl = QLabel(section, nav_host)
            sl.setObjectName("v2NavSection")
            nav_lay.addWidget(sl)
            for key, label, icon_name in items:
                btn = QPushButton(f"  {label}", nav_host)
                btn.setObjectName("v2NavBtn")
                btn.setIcon(make_v2_icon(icon_name))
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setAccessibleName(label)
                btn.clicked.connect(lambda _=False, k=key: self.navigate_to(k))
                nav_lay.addWidget(btn)
                self._nav_buttons[key] = btn
        nav_lay.addStretch()
        nav_scroll.setWidget(nav_host)
        sb_lay.addWidget(nav_scroll, stretch=1)

        self._sb_footer = QLabel("● Standby • 0.0% CPU • 0.0 FPS", sidebar)
        self._sb_footer.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; padding: 8px 8px 2px 8px;")
        sb_lay.addWidget(self._sb_footer)
        hlay.addWidget(sidebar)

        # --- Right Column (TopBar + Stacked Pages) ---
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        topbar = QFrame(root)
        topbar.setObjectName("v2TopBar")
        topbar.setFixedHeight(48)
        tb_lay = QHBoxLayout(topbar)
        tb_lay.setContentsMargins(20, 0, 16, 0)
        tb_lay.setSpacing(10)

        self._state_pill = QLabel("● STANDBY", topbar)
        self._state_pill.setStyleSheet(
            f"color: {TEXT_SECONDARY}; background: rgba(147,164,186,28);"
            " border-radius: 12px; padding: 4px 12px; font-size: 11px; font-weight: 700;"
        )
        self._cam_pill = QLabel("Camera: OFF", topbar)
        self._cam_pill.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        tb_lay.addWidget(self._state_pill)
        tb_lay.addWidget(self._cam_pill)
        tb_lay.addStretch()

        self._qs_btn = QPushButton("Quick Shield", topbar)
        self._qs_btn.setObjectName("v2SecondaryBtn")
        self._qs_btn.clicked.connect(lambda: self._ctrl.toggle_quick_shield())
        self._notif_btn = QPushButton("Alerts", topbar)
        self._notif_btn.setObjectName("v2SecondaryBtn")
        self._notif_btn.setIcon(make_v2_icon("bell"))
        self._notif_btn.clicked.connect(lambda: self.navigate_to("activity"))
        self._lock_btn = QPushButton("Lock", topbar)
        self._lock_btn.setObjectName("v2DangerBtn")
        self._lock_btn.setIcon(make_v2_icon("lock", DANGER))
        self._lock_btn.clicked.connect(self._ctrl.lock_workstation_now)
        tb_lay.addWidget(self._qs_btn)
        tb_lay.addWidget(self._notif_btn)
        tb_lay.addWidget(self._lock_btn)
        right.addWidget(topbar)

        # All 13 Navigation Pages
        self._stack = QStackedWidget(root)
        pages = [
            ("overview", OverviewPageV2(self._ctrl, self._stack)),
            ("live", LiveMonitorPageV2(self._ctrl, self._stack)),
            ("radar", PrivacyRadarPageV2(self._ctrl, self._stack)),
            ("detection", DetectionEnginePageV2(self._ctrl, self._stack)),
            ("protection", ProtectionCenterPageV2(self._ctrl, self._stack)),
            ("appguard", AppGuardPageV2(self._ctrl, self._stack)),
            ("gestures", GestureStudioPageV2(self._ctrl, self._stack)),
            ("automation", AutomationPageV2(self._ctrl, self._stack)),
            ("activity", ActivityCenterPageV2(self._ctrl, self._stack)),
            ("performance", PerformancePageV2(self._ctrl, self._stack)),
            ("privacy", PrivacyCenterPageV2(self._ctrl, self._stack)),
            ("settings", SettingsPageV2(self._ctrl, self._stack)),
            ("about", AboutPageV2(self._ctrl, self._stack)),
        ]
        for idx, (key, page) in enumerate(pages):
            self._stack.addWidget(page)
            self._page_indices[key] = idx
        right.addWidget(self._stack, stretch=1)
        hlay.addLayout(right, stretch=1)

    @property
    def page_keys(self) -> tuple[str, ...]:
        return tuple(self._page_indices.keys())

    def navigate_to(self, key: str) -> None:
        idx = self._page_indices.get(key)
        if idx is None:
            return
        self._stack.setCurrentIndex(idx)
        for k, btn in self._nav_buttons.items():
            active = (k == key)
            btn.setProperty("active", "true" if active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _build_tray(self) -> None:
        self._tray = QSystemTrayIcon(make_tray_icon(SUCCESS), self)
        self._tray.setToolTip("AirSign 2.0 — Webcam Privacy Shield")
        menu = QMenu()

        act_open = QAction("Open AirSign", self)
        act_open.triggered.connect(self._restore_from_tray)
        act_toggle = QAction("Toggle Protection", self)
        act_toggle.triggered.connect(lambda: self._ctrl.set_monitoring(not self._ctrl.monitoring_active))
        act_pause = QAction("Pause Monitoring", self)
        act_pause.triggered.connect(self._ctrl.toggle_pause)
        act_qs = QAction("Quick Shield", self)
        act_qs.triggered.connect(lambda: self._ctrl.toggle_quick_shield())
        act_lock = QAction("Lock Now", self)
        act_lock.triggered.connect(self._ctrl.lock_workstation_now)
        act_exit = QAction("Exit", self)
        act_exit.triggered.connect(self.quit_application)

        for a in (act_open, act_toggle, act_pause, act_qs, act_lock):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(act_exit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: self._restore_from_tray() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None
        )
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _connect_signals(self) -> None:
        self._ctrl.telemetry_updated.connect(self._on_telemetry)
        self._ctrl.notification_raised.connect(self._on_notification)

    def _on_telemetry(self, d: dict) -> None:
        active = bool(d["monitoring_active"])
        paused = bool(d["paused"])
        tier: RiskTier = d["tier"]
        col = tier_color(tier) if active and not paused else (WARNING if paused else TEXT_SECONDARY)
        label = "PAUSED" if paused else (f"{d['level'].value.replace('_', ' ')} ({d['risk_score']:.0f})" if active else "STANDBY")
        self._state_pill.setText(f"● {label}")
        self._state_pill.setStyleSheet(
            f"color: {col}; background: rgba(147,164,186,26);"
            " border-radius: 12px; padding: 4px 12px; font-size: 11px; font-weight: 700;"
        )
        self._cam_pill.setText(f"Camera: {d['camera_quality']}")
        self._sb_footer.setText(f"● {d['mode']} • {d['cpu_pct']:.1f}% CPU • {d['effective_fps']:.1f} FPS")
        self._notif_btn.setText(f"Alerts ({d['unread_notifications']})" if d["unread_notifications"] else "Alerts")

    def _on_notification(self, title: str, message: str, severity: str) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable() and self._ctrl.automation.permissions.allow_notifications:
            icon = (
                QSystemTrayIcon.MessageIcon.Critical
                if severity == "error"
                else QSystemTrayIcon.MessageIcon.Warning
                if severity == "warning"
                else QSystemTrayIcon.MessageIcon.Information
            )
            self._tray.showMessage(title, message, icon, 3500)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if not self._force_quit and self._ctrl.minimize_to_tray and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            event.ignore()
            return
        self._ctrl.shutdown()
        self._tray.hide()
        event.accept()

    def quit_application(self) -> None:
        self._force_quit = True
        self.close()
        QApplication.quit()
