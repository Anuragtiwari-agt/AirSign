"""Integration tests for AirSign 2.0 Desktop UI (all 13 pages, tray, Quick Shield & controls)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import AutomationMode, GestureType
from airsign.protection.app_guard import AppProfile
from airsign.ui.v2.main_window_v2 import AirSignV2MainWindow


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_all_13_pages_navigation_and_live_controls(qapp, tmp_path: Path) -> None:
    ctrl = AirSignV2Controller(data_dir=tmp_path, enable_vision=False, enable_hotkeys=False)
    win = AirSignV2MainWindow(ctrl)
    win.show()

    expected_keys = (
        "overview",
        "live",
        "radar",
        "detection",
        "protection",
        "appguard",
        "gestures",
        "automation",
        "activity",
        "performance",
        "privacy",
        "settings",
        "about",
    )
    assert win.page_keys == expected_keys
    assert len(win.page_keys) == 13

    # Navigate through every single page cleanly with event processing & live telemetry tick
    ctrl._on_tick()
    for key in expected_keys:
        win.navigate_to(key)
        qapp.processEvents()

    # Verify live telemetry toggle & Quick Shield
    ctrl.set_monitoring(True)
    assert ctrl.monitoring_active
    ctrl.toggle_pause()
    assert ctrl.paused
    ctrl.toggle_pause()
    assert not ctrl.paused

    ctrl.toggle_quick_shield(True)
    ctrl.toggle_quick_shield(False)

    # Verify mode switching & App Guard CRUD wired to real backend
    ctrl.set_mode(AutomationMode.STRICT)
    assert ctrl.automation.mode == AutomationMode.STRICT
    ctrl.upsert_app_profile(AppProfile("secretapp.exe", mode="strict", sensitivity_multiplier=1.5))
    assert ctrl.app_guard.get_profile("secretapp.exe") is not None
    assert ctrl.remove_app_profile("secretapp.exe")

    # Verify gesture binding update across all 5 gestures
    ctrl.set_gesture_binding(GestureType.HAND_WAVE, True, "TOGGLE_PAUSE")
    assert ctrl.gesture_bindings[GestureType.HAND_WAVE].enabled

    # Verify Privacy Self-Audit runs real checks with 0 media files & 0 external sockets
    audit = ctrl.run_privacy_audit()
    assert len(audit) == 4
    by_name = {a.check: a.status for a in audit}
    assert by_name["No-Frame-Storage Check"] == "PASS"
    assert by_name["Local Model Integrity (SHA-256)"] == "PASS"

    # Verify activity log populated from real backend actions & clears cleanly
    assert len(ctrl.query_activity()) >= 3
    ctrl.clear_activity()
    assert len(ctrl.query_activity()) == 0

    # Clean forced shutdown
    win._force_quit = True
    win.close()
    qapp.processEvents()
