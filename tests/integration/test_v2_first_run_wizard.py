"""Integration test for AirSign 2.0 10-step First-Run Wizard & onboarding persistence."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.first_run_wizard import (
    STEP_TITLES,
    FirstRunWizardV2,
    is_first_run_completed,
)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_first_run_wizard_10_steps_and_completion_persistence(qapp, tmp_path: Path) -> None:
    assert len(STEP_TITLES) == 10
    assert not is_first_run_completed(tmp_path)

    ctrl = AirSignV2Controller(data_dir=tmp_path, enable_vision=False, enable_hotkeys=False)
    wiz = FirstRunWizardV2(ctrl)
    assert wiz.step_count == 10
    assert wiz.current_step == 0

    # Walk all 10 steps forward
    for i in range(9):
        wiz._go_next()
        assert wiz.current_step == i + 1

    # Validate hotkeys step helper
    assert wiz._validate_hotkeys()

    # Complete wizard -> persists marker & never auto-locks by default
    wiz._finish()
    assert is_first_run_completed(tmp_path)
    assert not ctrl.automation.permissions.allow_auto_emergency_lock
    ctrl.shutdown()
