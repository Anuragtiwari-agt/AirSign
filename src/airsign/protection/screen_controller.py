"""Dedicated multi-monitor screen dimming controller (PySide6 overlay).

Uses translucent dark topmost overlays across every connected display instead of
fragile DDC/CI or vendor-specific monitor brightness APIs.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QScreen
from PySide6.QtWidgets import QWidget

from airsign.core.protection_types import DimConfig

logger = logging.getLogger("airsign.protection.screen_controller")


class _DimOverlayWindow(QWidget):
    def __init__(self, screen: QScreen, opacity: float, click_through: bool) -> None:
        super().__init__(None)
        self._opacity = opacity
        self._click_through = click_through
        self._apply_flags(click_through)
        self.sync_to_screen(screen)

    def _apply_flags(self, click_through: bool) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        if click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, click_through)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    def sync_to_screen(self, screen: QScreen) -> None:
        self.setGeometry(screen.geometry())
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(screen)

    def set_dim(self, opacity: float, click_through: bool) -> None:
        needs_reshow = (click_through != self._click_through) and self.isVisible()
        self._opacity = opacity
        if click_through != self._click_through:
            self._click_through = click_through
            self._apply_flags(click_through)
            if needs_reshow:
                self.show()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        alpha = max(0, min(255, int(round(self._opacity * 255))))
        painter.fillRect(self.rect(), QColor(5, 8, 18, alpha))


class ScreenController:
    """Controls configurable screen dimming across all connected monitors."""

    def __init__(self, config: DimConfig | None = None) -> None:
        self._cfg = config if config is not None else DimConfig()
        self._windows: dict[str, _DimOverlayWindow] = {}
        self._visible = False
        self._current_opacity = 0.0
        self._click_through = True
        self._signals_connected = False

    @property
    def is_dimmed(self) -> bool:
        return self._visible

    @property
    def current_opacity(self) -> float:
        return self._current_opacity

    @property
    def window_count(self) -> int:
        return len(self._windows)

    def update_config(self, config: DimConfig) -> None:
        self._cfg = config

    def _connect_screen_signals(self) -> None:
        if self._signals_connected:
            return
        app = QGuiApplication.instance()
        if app is None:
            return
        app.screenAdded.connect(self._on_screens_changed)
        app.screenRemoved.connect(self._on_screens_changed)
        self._signals_connected = True

    def _sync_windows(self, opacity: float, click_through: bool) -> None:
        screens = QGuiApplication.screens()
        if not screens:
            return
        active_keys: set[str] = set()
        for idx, screen in enumerate(screens):
            geo = screen.geometry()
            key = f"{screen.name() or idx}:{geo.x()},{geo.y()}"
            active_keys.add(key)
            win = self._windows.get(key)
            if win is None:
                win = _DimOverlayWindow(screen, opacity, click_through)
                self._windows[key] = win
            else:
                win.sync_to_screen(screen)
                win.set_dim(opacity, click_through)

        for stale in list(self._windows):
            if stale not in active_keys:
                w = self._windows.pop(stale)
                w.hide()
                w.deleteLater()

    def _on_screens_changed(self, _screen: QScreen | None = None) -> None:
        if self._visible:
            self._sync_windows(self._current_opacity, self._click_through)
            for w in self._windows.values():
                w.show()

    def set_dim(self, opacity: float, *, click_through: bool = True) -> None:
        clamped = max(self._cfg.min_opacity, min(self._cfg.max_opacity, opacity))
        self._connect_screen_signals()
        self._current_opacity = clamped
        self._click_through = click_through
        self._sync_windows(clamped, click_through)
        self._visible = True
        for w in self._windows.values():
            w.show()
            w.raise_()
        logger.debug("Screen dim ACTIVE (opacity=%.2f click_through=%s displays=%d)", clamped, click_through, len(self._windows))

    def clear(self) -> None:
        if not self._visible and self._current_opacity == 0.0:
            return
        self._visible = False
        self._current_opacity = 0.0
        for w in self._windows.values():
            w.hide()
        logger.debug("Screen dim CLEARED")

    def dispose(self) -> None:
        self.clear()
        for w in list(self._windows.values()):
            w.deleteLater()
        self._windows.clear()
