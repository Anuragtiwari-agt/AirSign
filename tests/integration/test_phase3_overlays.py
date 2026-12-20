"""Offscreen PySide6 integration tests for OverlayManager and ScreenController."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from airsign.core.enums import ThreatReason
from airsign.core.protection_types import OverlayConfig
from airsign.protection.overlay_manager import OverlayManager
from airsign.protection.screen_controller import ScreenController


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_overlay_manager_show_escape_latch_and_dispose(qapp: QApplication) -> None:
    recovered: list[bool] = []
    mgr = OverlayManager(
        OverlayConfig(allow_escape_recovery_when_unlatched=True),
        on_recover=lambda: recovered.append(True),
    )
    try:
        mgr.show(reason=ThreatReason.EXTRA_FACE, message="Test alert", manual_latch=False)
        assert mgr.is_visible is True
        assert mgr.window_count >= 1

        # Unlatched Escape triggers clean recovery
        first_win = next(iter(mgr._windows.values()))
        esc_evt = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        first_win.keyPressEvent(esc_evt)
        assert len(recovered) == 1

        # Manual latch blocks Escape dismissal (must use recovery button/hotkey)
        mgr.show(reason=ThreatReason.MANUAL_HOTKEY, message="Manual", manual_latch=True)
        first_win.keyPressEvent(esc_evt)
        assert len(recovered) == 1  # unchanged!

        mgr.hide()
        assert mgr.is_visible is False
    finally:
        mgr.dispose()


def test_screen_controller_dim_clamp_and_clear(qapp: QApplication) -> None:
    sc = ScreenController()
    try:
        sc.set_dim(0.99, click_through=True)
        assert sc.is_dimmed is True
        assert sc.current_opacity == 0.95  # clamped safely
        assert sc.window_count >= 1

        sc.clear()
        assert sc.is_dimmed is False
        assert sc.current_opacity == 0.0
    finally:
        sc.dispose()
