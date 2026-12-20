"""Offscreen PySide6 integration test covering MainWindow, all 8 pages, controller & persistence."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.app.controller import AirSignController
from airsign.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_main_window_navigation_and_controls(qapp: QApplication, tmp_path: Path) -> None:
    ctrl = AirSignController(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "airsign.db",
        enable_hardware=False,
        enable_hotkeys=False,
    )
    win = MainWindow(ctrl)
    try:
        ctrl.start()
        qapp.processEvents()

        # Verify all 8 pages navigate cleanly with zero errors
        for key in ("overview", "live", "detection", "protection", "gestures", "activity", "settings", "about"):
            win.navigate(key)
            qapp.processEvents()
            assert win._stack.currentWidget() is win._pages[key]

        # Test master toggle off/on persists state through controller
        ctrl.set_protection_enabled(False)
        qapp.processEvents()
        assert ctrl.protection_enabled is False

        ctrl.set_protection_enabled(True)
        qapp.processEvents()
        assert ctrl.protection_enabled is True

        # Trigger manual protect & recover cleanly
        ctrl.trigger_manual_protect()
        ctrl._tick()
        qapp.processEvents()
        assert ctrl._privacy.state.value == "PROTECTION_ACTIVE"

        ctrl.request_recovery()
        ctrl._tick()
        qapp.processEvents()
        assert ctrl._privacy.state.value == "MONITORING"

        # Verify SQLite activity log captured real events
        assert ctrl.repo.count() >= 4
    finally:
        win.quit_application()
        qapp.processEvents()
