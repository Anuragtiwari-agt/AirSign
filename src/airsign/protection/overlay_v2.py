"""AirSign 2.0 enhanced multi-monitor privacy overlay with animation & recovery countdown.

Documented Windows Platform Limitations (SECURE_DESKTOP_LIMITATIONS):
  - User-mode applications cannot render above Secure Desktop surfaces:
    UAC consent prompts, the Windows Lock Screen, or Ctrl+Alt+Del.
  - Exclusive-fullscreen DirectX/Vulkan games and hardware DRM overlays may
    appear above topmost Qt windows; borderless windowed apps are covered normally.
  - AirSign never calls BlockInput() or installs global keyboard hooks so the
    user can always recover control.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QKeyEvent,
    QPainter,
    QRadialGradient,
    QScreen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from airsign.core.enums import OverlayStyle, RiskTier
from airsign.protection.overlay_manager import (
    _apply_display_affinity,
    _assert_topmost_win32,
    _render_emblem,
)

logger = logging.getLogger("airsign.protection.overlay_v2")

SECURE_DESKTOP_LIMITATIONS: tuple[str, ...] = (
    "Cannot draw over UAC consent prompts (Secure Desktop).",
    "Cannot draw over the Windows Lock Screen or Ctrl+Alt+Del screen.",
    "Exclusive-fullscreen DirectX/Vulkan and DRM video surfaces may render above topmost overlays.",
    "Does not call BlockInput() or install global keyboard hooks — recovery remains accessible.",
)


@dataclass(frozen=True, slots=True)
class OverlayConfigV2:
    style: OverlayStyle = OverlayStyle.FROSTED_NAVY
    opacity: float = 0.96              # [0.25 .. 1.0]
    title: str = "Screen Protected"
    custom_message: str = "Privacy Shield is active to protect your screen."
    recovery_hint: str = "Click Recover Screen or press Ctrl+Alt+Shift+D to resume."
    animation_ms: int = 220
    multi_monitor: bool = True
    exclude_from_capture: bool = False
    allow_escape_when_unlatched: bool = True
    reassert_topmost_ms: int = 1000


class PrivacyOverlayV2Window(QWidget):
    """Single-display borderless topmost AirSign 2.0 shield with fade-in & countdown."""

    def __init__(
        self,
        screen: QScreen,
        config: OverlayConfigV2,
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
        self._tier = RiskTier.CRITICAL
        self._countdown_s = 0.0
        self._countdown_max_s = 2.0
        self._anim: QPropertyAnimation | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setWindowOpacity(max(0.25, min(1.0, config.opacity)))

        self._build_ui()
        self.sync_to_screen(screen)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 32)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setObjectName("shieldCardV2")
        card.setStyleSheet(
            "QFrame#shieldCardV2 {"
            " background-color: rgba(17, 28, 46, 232);"
            " border: 1px solid rgba(148, 163, 184, 58);"
            " border-radius: 18px;"
            "}"
        )
        card.setMinimumWidth(390)
        card.setMaximumWidth(540)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(38, 34, 38, 34)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._emblem = QLabel(card)
        self._emblem.setPixmap(_render_emblem("#FF5D6C", 56))
        self._emblem.setStyleSheet("background: transparent; border: none;")
        lay.addWidget(self._emblem, alignment=Qt.AlignmentFlag.AlignCenter)

        self._badge = QLabel("LEVEL 3 • PRIVACY SHIELD", card)
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge.setStyleSheet(
            "color: #FF5D6C; background-color: rgba(255, 93, 108, 34);"
            " border: 1px solid rgba(255, 93, 108, 105); border-radius: 12px;"
            " padding: 4px 14px; font-weight: 600; font-size: 11px; letter-spacing: 1px;"
        )
        lay.addWidget(self._badge, alignment=Qt.AlignmentFlag.AlignCenter)

        self._title = QLabel(self._cfg.title, card)
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont("Segoe UI Variable", 24)
        f.setBold(True)
        self._title.setFont(f)
        self._title.setStyleSheet("color: #F2F6FC;")
        lay.addWidget(self._title)

        self._msg = QLabel(self._cfg.custom_message, card)
        self._msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._msg.setWordWrap(True)
        self._msg.setStyleSheet("color: #93A4BA; font-size: 14px;")
        lay.addWidget(self._msg)

        # Recovery countdown section (shown only when stepping down)
        self._countdown_label = QLabel("", card)
        self._countdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._countdown_label.setStyleSheet("color: #36D99A; font-size: 12px; font-weight: 600;")
        self._countdown_label.setVisible(False)
        lay.addWidget(self._countdown_label)

        self._countdown_bar = QProgressBar(card)
        self._countdown_bar.setRange(0, 100)
        self._countdown_bar.setValue(0)
        self._countdown_bar.setTextVisible(False)
        self._countdown_bar.setFixedHeight(6)
        self._countdown_bar.setStyleSheet(
            "QProgressBar { background: rgba(147,164,186,40); border-radius: 3px; border: none; }"
            "QProgressBar::chunk { background: #36D99A; border-radius: 3px; }"
        )
        self._countdown_bar.setVisible(False)
        lay.addWidget(self._countdown_bar)

        if self._is_primary:
            self._hint = QLabel(self._cfg.recovery_hint, card)
            self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._hint.setWordWrap(True)
            self._hint.setStyleSheet("color: #64748B; font-size: 12px;")
            lay.addWidget(self._hint)

            row = QHBoxLayout()
            row.setSpacing(12)
            self._recover_btn = QPushButton("Recover Screen", card)
            self._recover_btn.setStyleSheet(
                "QPushButton { background: #55C8FF; color: #0B1120; font-weight: 600;"
                " font-size: 13px; border: none; border-radius: 8px; padding: 10px 22px; }"
                "QPushButton:hover { background: #7ED7FF; }"
            )
            self._recover_btn.clicked.connect(lambda: self._on_recover() if self._on_recover else None)
            row.addWidget(self._recover_btn)

            self._lock_btn = QPushButton("Lock Windows", card)
            self._lock_btn.setStyleSheet(
                "QPushButton { background: rgba(148,163,184,28); color: #F2F6FC;"
                " border: 1px solid rgba(148,163,184,70); border-radius: 8px;"
                " font-size: 13px; font-weight: 500; padding: 10px 20px; }"
                "QPushButton:hover { background: rgba(255,93,108,58); border-color: #FF5D6C; }"
            )
            self._lock_btn.clicked.connect(lambda: self._on_lock_now() if self._on_lock_now else None)
            row.addWidget(self._lock_btn)
            lay.addLayout(row)
        else:
            self._hint = None
            self._recover_btn = None
            self._lock_btn = None

        root.addWidget(card)

    def sync_to_screen(self, screen: QScreen) -> None:
        self._screen = screen
        self.setGeometry(screen.geometry())
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(screen)

    def update_content(
        self,
        *,
        config: OverlayConfigV2,
        message: str,
        badge: str,
        manual_latch: bool,
        tier: RiskTier,
        recovery_countdown_s: float = 0.0,
        recovery_total_s: float = 2.0,
    ) -> None:
        self._cfg = config
        self._manual_latch = manual_latch
        self._tier = tier
        self._countdown_s = max(0.0, recovery_countdown_s)
        self._countdown_max_s = max(0.1, recovery_total_s)

        accent = "#55C8FF" if manual_latch else ("#F3BD59" if tier == RiskTier.HIGH else "#FF5D6C")
        self._emblem.setPixmap(_render_emblem(accent, 56))
        self._badge.setText(badge)
        self._title.setText(config.title)
        self._msg.setText(message or config.custom_message)
        if self._hint is not None:
            self._hint.setText(config.recovery_hint)

        show_cd = self._countdown_s > 0.0 and not manual_latch
        self._countdown_label.setVisible(show_cd)
        self._countdown_bar.setVisible(show_cd)
        if show_cd:
            self._countdown_label.setText(f"Threat cleared — resuming in {self._countdown_s:.1f}s")
            pct = int(max(0.0, min(100.0, (1.0 - self._countdown_s / self._countdown_max_s) * 100.0)))
            self._countdown_bar.setValue(pct)

        _apply_display_affinity(int(self.winId()), config.exclude_from_capture)
        self.update()

    def show_animated(self) -> None:
        target = max(0.25, min(1.0, self._cfg.opacity))
        if self._cfg.animation_ms > 0:
            self.setWindowOpacity(0.0)
            self.show()
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setDuration(self._cfg.animation_ms)
            anim.setStartValue(0.0)
            anim.setEndValue(target)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim = anim
            anim.start()
        else:
            self.setWindowOpacity(target)
            self.show()
        self.raise_()
        _assert_topmost_win32(int(self.winId()))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            event.key() == Qt.Key.Key_Escape
            and not self._manual_latch
            and self._cfg.allow_escape_when_unlatched
            and self._on_recover is not None
        ):
            self._on_recover()
            return
        event.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        if self._cfg.style == OverlayStyle.OPAQUE_BLACK:
            painter.fillRect(rect, QColor("#04060D"))
        elif self._cfg.style == OverlayStyle.MINIMAL_SHIELD:
            painter.fillRect(rect, QColor("#0B1120"))
        else:
            grad = QRadialGradient(rect.center(), max(rect.width(), rect.height()) * 0.65)
            grad.setColorAt(0.0, QColor("#111C2E"))
            grad.setColorAt(0.65, QColor("#0B1120"))
            grad.setColorAt(1.0, QColor("#050811"))
            painter.fillRect(rect, grad)


class OverlayManagerV2:
    """Multi-monitor manager for PrivacyOverlayV2Window with display-change resilience."""

    def __init__(
        self,
        config: OverlayConfigV2 | None = None,
        *,
        on_recover: Callable[[], None] | None = None,
        on_lock_now: Callable[[], None] | None = None,
    ) -> None:
        self._cfg = config if config is not None else OverlayConfigV2()
        self._on_recover = on_recover
        self._on_lock_now = on_lock_now
        self._windows: dict[str, PrivacyOverlayV2Window] = {}
        self._visible = False
        self._signals_connected = False
        self._last_state: tuple[str, str, bool, RiskTier, float] = ("", "", False, RiskTier.LOW, 0.0)

        self._topmost_timer = QTimer()
        self._topmost_timer.setInterval(max(250, self._cfg.reassert_topmost_ms))
        self._topmost_timer.timeout.connect(self._reassert_topmost)

    @property
    def is_visible(self) -> bool:
        return self._visible

    @property
    def window_count(self) -> int:
        return len(self._windows)

    @property
    def config(self) -> OverlayConfigV2:
        return self._cfg

    def update_config(self, config: OverlayConfigV2) -> None:
        self._cfg = config
        self._topmost_timer.setInterval(max(250, config.reassert_topmost_ms))
        for win in self._windows.values():
            win.setWindowOpacity(max(0.25, min(1.0, config.opacity)))

    def _connect_screen_signals(self) -> None:
        if self._signals_connected:
            return
        app = QGuiApplication.instance()
        if app is None:
            return
        app.screenAdded.connect(self._on_screens_changed)
        app.screenRemoved.connect(self._on_screens_changed)
        self._signals_connected = True

    def _sync_windows(self) -> None:
        screens = QGuiApplication.screens()
        if not screens:
            return
        primary = QGuiApplication.primaryScreen()
        targets = screens if self._cfg.multi_monitor else ([primary] if primary else screens[:1])
        active_keys: set[str] = set()
        for idx, screen in enumerate(targets):
            g = screen.geometry()
            key = f"{screen.name() or idx}:{g.x()},{g.y()}"
            active_keys.add(key)
            is_primary = (screen == primary) or (primary is None and idx == 0)
            win = self._windows.get(key)
            if win is None:
                win = PrivacyOverlayV2Window(
                    screen,
                    self._cfg,
                    is_primary=is_primary,
                    on_recover=self._on_recover,
                    on_lock_now=self._on_lock_now,
                )
                self._windows[key] = win
            else:
                win.sync_to_screen(screen)
        for stale in list(self._windows):
            if stale not in active_keys:
                w = self._windows.pop(stale)
                w.hide()
                w.deleteLater()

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
        message: str = "",
        badge: str = "LEVEL 3 • PRIVACY SHIELD",
        manual_latch: bool = False,
        tier: RiskTier = RiskTier.CRITICAL,
        recovery_countdown_s: float = 0.0,
        recovery_total_s: float = 2.0,
    ) -> None:
        self._connect_screen_signals()
        state = (message, badge, manual_latch, tier, round(recovery_countdown_s, 1))
        if self._visible and state == self._last_state and self._windows:
            return
        was_visible = self._visible
        self._last_state = state
        self._sync_windows()
        self._visible = True
        for win in self._windows.values():
            win.update_content(
                config=self._cfg,
                message=message,
                badge=badge,
                manual_latch=manual_latch,
                tier=tier,
                recovery_countdown_s=recovery_countdown_s,
                recovery_total_s=recovery_total_s,
            )
            if not was_visible:
                win.show_animated()
            elif not win.isVisible():
                win.show()
                win.raise_()
        self._topmost_timer.start()

    def hide(self) -> None:
        self._topmost_timer.stop()
        if not self._visible and not any(w.isVisible() for w in self._windows.values()):
            return
        self._visible = False
        for win in self._windows.values():
            win.hide()

    def emergency_dismiss(self) -> None:
        """Immediate guaranteed dismissal bypassing animations and timers."""
        self._topmost_timer.stop()
        self._visible = False
        for win in self._windows.values():
            win.setWindowOpacity(0.0)
            win.hide()
        logger.warning("OverlayManagerV2 emergency_dismiss invoked")

    def dispose(self) -> None:
        self.emergency_dismiss()
        for win in list(self._windows.values()):
            win.deleteLater()
        self._windows.clear()
