"""Multi-monitor borderless fullscreen topmost privacy overlay (PySide6).

Design & Safety Guarantees:
  - Creates one frameless topmost widget per connected QScreen (handles mixed DPI).
  - Dynamically rebuilds/repositions on screenAdded, screenRemoved, and geometryChanged.
  - Uses solid opaque dark navy / minimal shield artwork (zero hidden desktop capture!).
  - NEVER traps the user: provides visible Recover button, optional Escape recovery
    when unlatched, and never installs global keyboard/input blocking hooks.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QKeyEvent,
    QPainter,
    QPixmap,
    QRadialGradient,
    QScreen,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from airsign.core.enums import OverlayStyle, ThreatReason
from airsign.core.protection_types import OverlayConfig

logger = logging.getLogger("airsign.protection.overlay_manager")

WDA_EXCLUDEFROMCAPTURE = 0x00000011
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010

_SHUTTER_FRAME_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
    '<path fill="#F2F6FC" d="M 76 28 H 184 A 14 14 0 0 1 184 56 H 76 '
    'A 20 20 0 0 0 56 76 V 184 A 14 14 0 0 1 28 184 V 76 A 48 48 0 0 1 76 28 Z"/>'
    '<path fill="{accent}" d="M 228 107.8 V 180 A 48 48 0 0 1 180 228 H 107.8 '
    'A 14 14 0 0 1 97.9 204.1 L 204.1 97.9 A 14 14 0 0 1 228 107.8 Z"/>'
    '<path fill="{accent}" d="M 112 86 A 26 26 0 1 1 112 138 A 26 26 0 1 1 112 86 Z"/>'
    "</svg>"
)


def _render_emblem(accent_hex: str, size: int = 56) -> QPixmap:
    svg = _SHUTTER_FRAME_SVG.format(accent=accent_hex)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return pm


def _apply_display_affinity(hwnd: int, exclude: bool) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        affinity = WDA_EXCLUDEFROMCAPTURE if exclude else 0
        ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, affinity)
    except Exception as exc:
        logger.debug("SetWindowDisplayAffinity skipped: %s", exc)


def _assert_topmost_win32(hwnd: int) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        ctypes.windll.user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
    except Exception as exc:
        logger.debug("SetWindowPos topmost error: %s", exc)


class PrivacyOverlayWindow(QWidget):
    """Single-screen borderless fullscreen privacy shield widget."""

    def __init__(
        self,
        screen: QScreen,
        config: OverlayConfig,
        *,
        is_primary: bool,
        on_recover: Callable[[], None] | None = None,
        on_lock_now: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(None)
        self._screen = screen
        self._cfg = config
        self._is_primary = is_primary
        self._on_recover = on_recover
        self._on_lock_now = on_lock_now
        self._manual_latch = False
        self._reason_text = config.custom_message
        self._badge_text = "SHIELD ACTIVE"
        self._accent_color = QColor("#EF4444")

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._build_ui()
        self.sync_to_screen(screen)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 32)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setObjectName("shieldCard")
        card.setStyleSheet(
            """
            QFrame#shieldCard {
                background-color: rgba(17, 26, 48, 224);
                border: 1px solid rgba(148, 163, 184, 52);
                border-radius: 16px;
            }
            """
        )
        card.setMaximumWidth(520)
        card.setMinimumWidth(380)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._emblem_label = QLabel(card)
        self._emblem_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._emblem_label.setPixmap(_render_emblem("#FF5D6C", 54))
        self._emblem_label.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self._emblem_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self._badge_label = QLabel(self._badge_text, card)
        self._badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge_label.setStyleSheet(
            "color: #EF4444; background-color: rgba(239, 68, 68, 36); "
            "border: 1px solid rgba(239, 68, 68, 100); border-radius: 12px; "
            "padding: 4px 14px; font-weight: 600; font-size: 11px; letter-spacing: 1px;"
        )
        layout.addWidget(self._badge_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self._title_label = QLabel("Screen Protected", card)
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = QFont("Segoe UI Variable", 24)
        title_font.setBold(True)
        self._title_label.setFont(title_font)
        self._title_label.setStyleSheet("color: #F1F5F9;")
        layout.addWidget(self._title_label)

        self._reason_label = QLabel(self._reason_text, card)
        self._reason_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._reason_label.setWordWrap(True)
        self._reason_label.setStyleSheet("color: #94A3B8; font-size: 14px;")
        layout.addWidget(self._reason_label)

        if self._is_primary:
            self._hint_label = QLabel(self._cfg.recovery_hint, card)
            self._hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._hint_label.setWordWrap(True)
            self._hint_label.setStyleSheet("color: #64748B; font-size: 12px; margin-top: 4px;")
            layout.addWidget(self._hint_label)

            btn_row = QHBoxLayout()
            btn_row.setSpacing(12)

            self._recover_btn = QPushButton("Recover Screen", card)
            self._recover_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._recover_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #22D3EE;
                    color: #070B16;
                    font-weight: 600;
                    font-size: 13px;
                    border: none;
                    border-radius: 8px;
                    padding: 10px 22px;
                }
                QPushButton:hover { background-color: #67E8F9; }
                """
            )
            self._recover_btn.clicked.connect(self._handle_recover_click)
            btn_row.addWidget(self._recover_btn)

            self._lock_btn = QPushButton("Lock Windows", card)
            self._lock_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._lock_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: rgba(148, 163, 184, 28);
                    color: #F1F5F9;
                    font-weight: 500;
                    font-size: 13px;
                    border: 1px solid rgba(148, 163, 184, 70);
                    border-radius: 8px;
                    padding: 10px 20px;
                }
                QPushButton:hover { background-color: rgba(239, 68, 68, 60); border-color: #EF4444; }
                """
            )
            self._lock_btn.clicked.connect(self._handle_lock_click)
            btn_row.addWidget(self._lock_btn)
            layout.addLayout(btn_row)
        else:
            self._hint_label = None
            self._recover_btn = None
            self._lock_btn = None

        root.addWidget(card)

    def sync_to_screen(self, screen: QScreen) -> None:
        self._screen = screen
        geo = screen.geometry()
        self.setGeometry(geo)
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(screen)

    def update_state(
        self,
        *,
        config: OverlayConfig,
        reason: ThreatReason,
        message: str,
        manual_latch: bool,
    ) -> None:
        self._cfg = config
        self._manual_latch = manual_latch
        if manual_latch:
            self._badge_text = "MANUAL PRIVACY LOCK"
            self._accent_color = QColor("#22D3EE")
            badge_css = (
                "color: #22D3EE; background-color: rgba(34, 211, 238, 30); "
                "border: 1px solid rgba(34, 211, 238, 110); border-radius: 12px; "
                "padding: 4px 14px; font-weight: 600; font-size: 11px; letter-spacing: 1px;"
            )
        else:
            self._badge_text = "PRIVACY ALERT" if reason != ThreatReason.NONE else "SHIELD ACTIVE"
            self._accent_color = QColor("#EF4444")
            badge_css = (
                "color: #EF4444; background-color: rgba(239, 68, 68, 36); "
                "border: 1px solid rgba(239, 68, 68, 100); border-radius: 12px; "
                "padding: 4px 14px; font-weight: 600; font-size: 11px; letter-spacing: 1px;"
            )

        self._badge_label.setText(self._badge_text)
        self._badge_label.setStyleSheet(badge_css)
        self._emblem_label.setPixmap(_render_emblem("#55C8FF" if manual_latch else "#FF5D6C", 54))
        display_msg = message if (config.show_reason and message) else config.custom_message
        self._reason_label.setText(display_msg)
        if self._hint_label is not None:
            self._hint_label.setText(config.recovery_hint)
        if self._recover_btn is not None:
            self._recover_btn.setVisible(config.allow_click_to_recover_when_safe or manual_latch)
        _apply_display_affinity(int(self.winId()), config.exclude_from_capture)
        self.update()

    def _handle_recover_click(self) -> None:
        if self._on_recover is not None:
            self._on_recover()

    def _handle_lock_click(self) -> None:
        if self._on_lock_now is not None:
            self._on_lock_now()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        # Prevent accidental Escape dismissal on manually latched overlays, while preserving
        # clean recovery when unlatched and explicitly enabled.
        if (
            event.key() == Qt.Key.Key_Escape
            and not self._manual_latch
            and self._cfg.allow_escape_recovery_when_unlatched
        ):
            self._handle_recover_click()
            return
        event.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        # Never allow accidental Alt+F4 to crash the host app; ignore while shown
        event.ignore()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        if self._cfg.style == OverlayStyle.OPAQUE_BLACK:
            painter.fillRect(rect, QColor("#04060D"))
        elif self._cfg.style == OverlayStyle.MINIMAL_SHIELD:
            painter.fillRect(rect, QColor("#070B16"))
        else:
            grad = QRadialGradient(rect.center(), max(rect.width(), rect.height()) * 0.65)
            grad.setColorAt(0.0, QColor("#101D38"))
            grad.setColorAt(0.65, QColor("#091021"))
            grad.setColorAt(1.0, QColor("#050811"))
            painter.fillRect(rect, grad)


class OverlayManager:
    """Manages one PrivacyOverlayWindow per connected display with dynamic screen sync."""

    def __init__(
        self,
        config: OverlayConfig | None = None,
        *,
        on_recover: Callable[[], None] | None = None,
        on_lock_now: Callable[[], None] | None = None,
    ) -> None:
        self._cfg = config if config is not None else OverlayConfig()
        self._on_recover = on_recover
        self._on_lock_now = on_lock_now
        self._windows: dict[str, PrivacyOverlayWindow] = {}
        self._visible = False
        self._last_reason = ThreatReason.NONE
        self._last_message = ""
        self._last_latch = False
        self._signals_connected = False

        self._topmost_timer = QTimer()
        self._topmost_timer.setInterval(max(250, self._cfg.reassert_topmost_ms))
        self._topmost_timer.timeout.connect(self._reassert_topmost)

    @property
    def is_visible(self) -> bool:
        return self._visible

    @property
    def window_count(self) -> int:
        return len(self._windows)

    def update_config(self, config: OverlayConfig) -> None:
        self._cfg = config
        self._topmost_timer.setInterval(max(250, config.reassert_topmost_ms))
        for win in self._windows.values():
            win.update_state(
                config=self._cfg,
                reason=self._last_reason,
                message=self._last_message,
                manual_latch=self._last_latch,
            )

    def _connect_screen_signals(self) -> None:
        if self._signals_connected:
            return
        app = QGuiApplication.instance()
        if app is None:
            return
        app.screenAdded.connect(self._on_screens_changed)
        app.screenRemoved.connect(self._on_screens_changed)
        self._signals_connected = True

    def _screen_key(self, screen: QScreen, idx: int) -> str:
        name = screen.name() or f"screen-{idx}"
        geo = screen.geometry()
        return f"{name}:{geo.x()},{geo.y()}"

    def _sync_windows(self) -> None:
        screens = QGuiApplication.screens()
        if not screens:
            return
        primary = QGuiApplication.primaryScreen()
        active_keys: set[str] = set()

        for idx, screen in enumerate(screens):
            key = self._screen_key(screen, idx)
            active_keys.add(key)
            is_primary = (screen == primary) or (primary is None and idx == 0)
            win = self._windows.get(key)
            if win is None:
                win = PrivacyOverlayWindow(
                    screen,
                    self._cfg,
                    is_primary=is_primary,
                    on_recover=self._on_recover,
                    on_lock_now=self._on_lock_now,
                )
                self._windows[key] = win
            else:
                win.sync_to_screen(screen)
            win.update_state(
                config=self._cfg,
                reason=self._last_reason,
                message=self._last_message,
                manual_latch=self._last_latch,
            )

        # Remove windows for disconnected displays
        for stale_key in list(self._windows):
            if stale_key not in active_keys:
                win = self._windows.pop(stale_key)
                win.hide()
                win.deleteLater()

    def _on_screens_changed(self, _screen: QScreen | None = None) -> None:
        if self._visible:
            self._sync_windows()
            for win in self._windows.values():
                win.show()
                win.raise_()
                _assert_topmost_win32(int(win.winId()))

    def _reassert_topmost(self) -> None:
        if not self._visible:
            return
        for win in self._windows.values():
            win.raise_()
            _assert_topmost_win32(int(win.winId()))

    def show(
        self,
        *,
        reason: ThreatReason = ThreatReason.NONE,
        message: str = "",
        manual_latch: bool = False,
    ) -> None:
        self._connect_screen_signals()
        # Idempotent fast-path: avoid re-syncing & log-spamming on every 100ms engine tick
        if (
            self._visible
            and reason == self._last_reason
            and message == self._last_message
            and manual_latch == self._last_latch
            and self._windows
            and all(w.isVisible() for w in self._windows.values())
        ):
            return
        self._last_reason = reason
        self._last_message = message
        self._last_latch = manual_latch
        self._sync_windows()
        self._visible = True
        for win in self._windows.values():
            win.show()
            win.raise_()
            _assert_topmost_win32(int(win.winId()))
        self._topmost_timer.start()
        logger.info("Privacy overlay SHOWN across %d display(s) (reason=%s latch=%s)", len(self._windows), reason.value, manual_latch)

    def hide(self) -> None:
        self._topmost_timer.stop()
        if not self._visible and not any(w.isVisible() for w in self._windows.values()):
            return
        self._visible = False
        for win in self._windows.values():
            win.hide()
        logger.info("Privacy overlay HIDDEN")

    def dispose(self) -> None:
        self.hide()
        for win in list(self._windows.values()):
            win.deleteLater()
        self._windows.clear()
