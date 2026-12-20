"""Main AirSign Windows 11-inspired dark glassmorphism application shell."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from airsign import APP_NAME
from airsign.app.controller import AirSignController, LiveSnapshot
from airsign.core.enums import CameraState, ProtectionState
from airsign.ui.pages.about_page import AboutPage
from airsign.ui.pages.activity_page import ActivityPage
from airsign.ui.pages.detection_page import DetectionPage
from airsign.ui.pages.gestures_page import GesturesPage
from airsign.ui.pages.live_monitor_page import LiveMonitorPage
from airsign.ui.pages.overview_page import OverviewPage
from airsign.ui.pages.protection_page import ProtectionPage
from airsign.ui.pages.settings_page import SettingsPage
from airsign.ui.theme import (
    ACCENT,
    DANGER,
    SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    build_stylesheet,
    make_brand_icon,
    make_icon,
    render_svg_pixmap,
    shutter_frame_svg,
)
from airsign.ui.tray import SystemTrayController
from airsign.ui.widgets import StatusPill
from airsign.windows.dwm import apply_windows_styling
from airsign.windows.session_monitor import WinSessionEventFilter

_NAV_ITEMS: list[tuple[str, str, str]] = [
    ("overview", "Overview", "overview"),
    ("live", "Live Monitor", "live"),
    ("detection", "Detection", "detection"),
    ("protection", "Protection", "protection"),
    ("gestures", "Gestures && Hotkeys", "gestures"),
    ("activity", "Activity", "activity"),
    ("settings", "Settings", "settings"),
    ("about", "About", "about"),
]


class MainWindow(QMainWindow):
    """Commercial-grade frameless dark glassmorphism desktop shell."""

    def __init__(self, controller: AirSignController) -> None:
        super().__init__()
        self._ctrl = controller
        self._allow_quit = False
        self._drag_pos: QPoint | None = None
        self._nav_buttons: dict[str, QPushButton] = {}
        self._pages: dict[str, QWidget] = {}

        self.setWindowTitle(f"{APP_NAME} — Privacy Shield")
        self.setWindowIcon(make_brand_icon(ACCENT, 64))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.resize(1220, 760)
        self.setMinimumSize(1020, 660)
        self.setStyleSheet(build_stylesheet())

        self._build_ui()
        apply_windows_styling(int(self.winId()))

        self._tray = SystemTrayController(
            self._ctrl,
            on_open=self.restore_from_tray,
            on_exit=self.quit_application,
            parent=self,
        )
        self._tray.show()

        self._session_filter = WinSessionEventFilter(
            int(self.winId()),
            on_locked=self._ctrl.on_os_session_locked,
            on_unlocked=self._ctrl.on_os_session_unlocked,
        )
        self._session_filter.register()
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._session_filter)

        self._ctrl.snapshotUpdated.connect(self._update_chrome)
        self.navigate("overview")

    def _build_ui(self) -> None:
        root_widget = QWidget(self)
        root_widget.setObjectName("rootWindow")
        root_layout = QVBoxLayout(root_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Top Bar ---
        self._top_bar = QWidget(root_widget)
        self._top_bar.setObjectName("topBar")
        self._top_bar.setFixedHeight(48)
        tb = QHBoxLayout(self._top_bar)
        tb.setContentsMargins(16, 0, 10, 0)
        tb.setSpacing(10)

        self._top_state_pill = StatusPill("INITIALIZING", TEXT_SECONDARY, self._top_bar)
        self._top_cam_pill = StatusPill("CAMERA", TEXT_SECONDARY, self._top_bar)
        tb.addWidget(self._top_state_pill)
        tb.addWidget(self._top_cam_pill)
        tb.addStretch()

        self._notif_btn = QPushButton(self._top_bar)
        self._notif_btn.setObjectName("titleBarBtn")
        self._notif_btn.setIcon(make_icon("bell", TEXT_SECONDARY, 18))
        self._notif_btn.setToolTip("Notifications")
        self._notif_btn.setAccessibleName("Open notifications")
        self._notif_btn.clicked.connect(self._show_notifications)
        tb.addWidget(self._notif_btn)

        settings_btn = QPushButton(self._top_bar)
        settings_btn.setObjectName("titleBarBtn")
        settings_btn.setIcon(make_icon("settings", TEXT_SECONDARY, 18))
        settings_btn.setToolTip("Settings")
        settings_btn.setAccessibleName("Open settings")
        settings_btn.clicked.connect(lambda: self.navigate("settings"))
        tb.addWidget(settings_btn)

        min_btn = QPushButton(self._top_bar)
        min_btn.setObjectName("titleBarBtn")
        min_btn.setIcon(make_icon("minimize", TEXT_SECONDARY, 16))
        min_btn.setToolTip("Minimize")
        min_btn.setAccessibleName("Minimize window")
        min_btn.clicked.connect(self.showMinimized)
        tb.addWidget(min_btn)

        max_btn = QPushButton(self._top_bar)
        max_btn.setObjectName("titleBarBtn")
        max_btn.setIcon(make_icon("maximize", TEXT_SECONDARY, 14))
        max_btn.setToolTip("Maximize / Restore")
        max_btn.setAccessibleName("Maximize or restore window")
        max_btn.clicked.connect(self._toggle_maximize)
        tb.addWidget(max_btn)

        close_btn = QPushButton(self._top_bar)
        close_btn.setObjectName("titleBarClose")
        close_btn.setFixedSize(34, 30)
        close_btn.setIcon(make_icon("close", TEXT_PRIMARY, 16))
        close_btn.setToolTip("Close to tray")
        close_btn.setAccessibleName("Close window")
        close_btn.clicked.connect(self.close)
        tb.addWidget(close_btn)

        root_layout.addWidget(self._top_bar)

        # --- Body: Sidebar + Stacked Pages ---
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        sidebar = QWidget(root_widget)
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(226)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 18, 14, 16)
        sb.setSpacing(6)

        # Brand Header (Apex Eye logo)
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 2, 8, 14)
        brand_row.setSpacing(10)
        self._logo_lbl = QLabel(sidebar)
        self._logo_lbl.setPixmap(render_svg_pixmap(shutter_frame_svg("#F2F6FC", ACCENT), 32))
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_name = QLabel(APP_NAME, sidebar)
        brand_name.setStyleSheet("font-size: 16px; font-weight: 700; color: #F2F6FC;")
        brand_sub = QLabel("Privacy Shield", sidebar)
        brand_sub.setStyleSheet("font-size: 10px; color: #93A4BA; letter-spacing: 0.6px;")
        brand_col.addWidget(brand_name)
        brand_col.addWidget(brand_sub)
        brand_row.addWidget(self._logo_lbl)
        brand_row.addLayout(brand_col)
        brand_row.addStretch()
        sb.addLayout(brand_row)

        for key, label, icon_name in _NAV_ITEMS:
            btn = QPushButton(f"  {label}", sidebar)
            btn.setObjectName("navBtn")
            btn.setIcon(make_icon(icon_name, TEXT_SECONDARY, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setAccessibleName(f"Navigate to {label}")
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate(k))
            self._nav_buttons[key] = btn
            sb.addWidget(btn)

        sb.addStretch()

        # Compact footer health pill
        self._footer_lbl = QLabel("Shield initializing...", sidebar)
        self._footer_lbl.setStyleSheet(
            "background-color: rgba(11, 17, 32, 185); border: 1px solid rgba(147,164,186,40); "
            "border-radius: 10px; padding: 10px; font-size: 11px; color: #93A4BA;"
        )
        sb.addWidget(self._footer_lbl)
        body.addWidget(sidebar)

        # Stacked content pages
        self._stack = QStackedWidget(root_widget)
        overview = OverviewPage(self._ctrl, self)
        overview.navigateRequested.connect(self.navigate)
        self._pages = {
            "overview": overview,
            "live": LiveMonitorPage(self._ctrl, self),
            "detection": DetectionPage(self._ctrl, self),
            "protection": ProtectionPage(self._ctrl, self),
            "gestures": GesturesPage(self._ctrl, self),
            "activity": ActivityPage(self._ctrl, self),
            "settings": SettingsPage(self._ctrl, self),
            "about": AboutPage(self),
        }
        for page in self._pages.values():
            self._stack.addWidget(page)
        body.addWidget(self._stack, stretch=1)

        root_layout.addLayout(body, stretch=1)
        self.setCentralWidget(root_widget)

    def navigate(self, key: str) -> None:
        if key not in self._pages:
            return
        self._stack.setCurrentWidget(self._pages[key])
        for k, btn in self._nav_buttons.items():
            active = k == key
            btn.setProperty("active", "true" if active else "false")
            icon_name = next(i for kk, _lbl, i in _NAV_ITEMS if kk == k)
            btn.setIcon(make_icon(icon_name, ACCENT if active else TEXT_SECONDARY, 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _update_chrome(self, s: LiveSnapshot) -> None:
        if s.state == ProtectionState.PROTECTION_ACTIVE:
            st_col, st_txt = DANGER, "PROTECTED"
        elif s.state == ProtectionState.SUSPICIOUS:
            st_col, st_txt = WARNING, "SUSPICIOUS"
        elif s.state == ProtectionState.ERROR:
            st_col, st_txt = DANGER, "ERROR"
        elif s.state == ProtectionState.PAUSED:
            st_col, st_txt = WARNING, "PAUSED"
        elif s.state == ProtectionState.IDLE:
            st_col, st_txt = TEXT_SECONDARY, "OFF"
        else:
            st_col, st_txt = SUCCESS, "MONITORING"

        self._top_state_pill.set_state(st_txt, st_col)
        self._logo_lbl.setPixmap(render_svg_pixmap(shutter_frame_svg("#F2F6FC", st_col), 32))

        cam_col = SUCCESS if s.camera_state == CameraState.ACTIVE else (
            WARNING if s.camera_state in (CameraState.CONNECTING, CameraState.RECONNECTING) else DANGER
        )
        self._top_cam_pill.set_state(f"CAM: {s.camera_state.value}", cam_col)

        bell_col = ACCENT if s.unread_notifications > 0 else TEXT_SECONDARY
        self._notif_btn.setIcon(make_icon("bell", bell_col, 18))
        self._notif_btn.setText(f" {s.unread_notifications}" if s.unread_notifications > 0 else "")

        self._footer_lbl.setText(f"{st_txt} · {s.camera_fps:.0f} FPS · {s.cpu_pct:.1f}% CPU")

    def _show_notifications(self) -> None:
        self._ctrl.mark_notifications_read()
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #111C2E; color: #F2F6FC; border: 1px solid rgba(147,164,186,55); "
            "border-radius: 8px; padding: 8px; min-width: 280px; }"
        )
        items = self._ctrl.notifications[:6]
        if not items:
            lbl = QLabel("No notifications yet.", menu)
            lbl.setStyleSheet("color: #93A4BA; padding: 8px;")
            wa = QWidgetAction(menu)
            wa.setDefaultWidget(lbl)
            menu.addAction(wa)
        else:
            for title, body, ts_ms in items:
                ts = datetime.fromtimestamp(ts_ms / 1000.0).strftime("%H:%M")
                lbl = QLabel(f"<b>{title}</b> <span style='color:#667A94'>({ts})</span><br/><span style='color:#93A4BA'>{body}</span>", menu)
                lbl.setWordWrap(True)
                lbl.setStyleSheet("padding: 6px 8px; font-size: 12px;")
                wa = QWidgetAction(menu)
                wa.setDefaultWidget(lbl)
                menu.addAction(wa)
        menu.exec(self._notif_btn.mapToGlobal(self._notif_btn.rect().bottomLeft()))

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= self._top_bar.height():
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_pos is not None and not self.isMaximized():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        live_page = self._pages.get("live")
        if isinstance(live_page, LiveMonitorPage):
            live_page.set_window_minimized(self.isMinimized())

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if not self._allow_quit and self._ctrl.config.general.minimize_to_tray_on_close:
            event.ignore()
            self.hide()
            self._tray.show_notification("AirSign Running in Tray", "Protection continues in the background. Right-click tray icon to exit.")
            return
        app = QApplication.instance()
        if app is not None:
            app.removeNativeEventFilter(self._session_filter)
        self._session_filter.unregister()
        self._ctrl.shutdown()
        self._tray.hide()
        event.accept()

    def quit_application(self) -> None:
        self._allow_quit = True
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()
