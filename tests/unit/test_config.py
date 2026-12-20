"""Unit tests for VisionConfig validation, presets, and atomic JSON serialization."""

from __future__ import annotations

from pathlib import Path

import pytest

from airsign.core.config import CameraConfig, GazeConfig, SchedulerConfig, VisionConfig
from airsign.core.enums import GestureSensitivity, PowerProfile
from airsign.core.errors import ConfigValidationError
from conftest import make_calibration


def test_config_roundtrip_json(tmp_path: Path) -> None:
    cfg = VisionConfig(calibration=make_calibration(yaw=4.5, pitch=-3.2))
    out = tmp_path / "config.json"
    cfg.save_json(out)

    loaded = VisionConfig.load_json(out)
    assert loaded.calibration.calibrated is True
    assert loaded.calibration.base_yaw_deg == 4.5
    assert loaded.calibration.base_pitch_deg == -3.2
    assert not out.with_suffix(".tmp").exists()


def test_config_validation_rejects_invalid_values() -> None:
    with pytest.raises(ConfigValidationError):
        VisionConfig(camera=CameraConfig(width=80)).validate()
    with pytest.raises(ConfigValidationError):
        VisionConfig(gaze=GazeConfig(yaw_left_deg=10.0)).validate()
    with pytest.raises(ConfigValidationError):
        VisionConfig(gaze=GazeConfig(pitch_up_deg=-5.0)).validate()


def test_power_profile_and_gesture_presets() -> None:
    eco = SchedulerConfig.for_profile(PowerProfile.ECO)
    perf = SchedulerConfig.for_profile(PowerProfile.PERFORMANCE)
    assert eco.face_hz < perf.face_hz
    assert eco.hand_hz < perf.hand_hz

    cfg_low = VisionConfig().with_gesture_sensitivity(GestureSensitivity.LOW)
    cfg_high = VisionConfig().with_gesture_sensitivity(GestureSensitivity.HIGH)
    assert cfg_low.gesture.min_hand_confidence > cfg_high.gesture.min_hand_confidence
    assert cfg_low.gesture.dwell_time_s > cfg_high.gesture.dwell_time_s
