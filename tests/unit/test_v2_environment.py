"""Unit tests for AirSign 2.0 EnvironmentMonitor & lighting/obstruction/freeze detection."""

from __future__ import annotations

import numpy as np

from airsign.core.config import CameraConfig
from airsign.core.enums import FrameQuality
from airsign.vision.frame_quality import EnvironmentMonitor


def _textured_frame(base: int = 128, shift: int = 0) -> np.ndarray:
    """Create a realistic structured image whose contrast survives 64x48 downsampling."""
    y, x = np.mgrid[0:240, 0:320]
    pattern = ((x + shift) // 24 + (y + shift // 2) // 24) % 2
    img = np.where(pattern == 0, base - 55, base + 55)
    return np.clip(img[..., None].repeat(3, axis=2), 0, 255).astype(np.uint8)


def test_ok_frame_quality_and_score() -> None:
    mon = EnvironmentMonitor(CameraConfig())
    f1 = _textured_frame(128, shift=0)
    f2 = _textured_frame(128, shift=12)
    h1 = mon.update(f1, 0.0)
    h2 = mon.update(f2, 0.5)
    assert h1.diagnostics.quality == FrameQuality.OK
    assert h2.diagnostics.quality == FrameQuality.OK
    assert not h2.is_obstructed
    assert not h2.is_frozen
    assert 0.7 <= h2.quality_score <= 1.0
    assert h2.warning == ""


def test_dark_obstruction_persistence() -> None:
    mon = EnvironmentMonitor(CameraConfig(), obstruction_timeout_s=1.5)
    dark = np.full((240, 320, 3), 5, dtype=np.uint8)
    h0 = mon.update(dark, 10.0)
    assert h0.diagnostics.quality == FrameQuality.DARK_OR_COVERED
    assert not h0.is_obstructed

    h1 = mon.update(dark, 11.6)
    assert h1.is_obstructed
    assert h1.obstructed_duration_s >= 1.5
    assert h1.quality_score <= 0.1
    assert "covered" in h1.warning.lower() or "dark" in h1.warning.lower()

    # Recovery clears obstruction
    h2 = mon.update(_textured_frame(128, shift=6), 12.0)
    assert not h2.is_obstructed
    assert h2.diagnostics.quality == FrameQuality.OK


def test_overexposed_and_flat_signal_priority() -> None:
    mon = EnvironmentMonitor(CameraConfig())
    bright = np.full((240, 320, 3), 252, dtype=np.uint8)
    hb = mon.update(bright, 0.0)
    assert hb.diagnostics.quality == FrameQuality.OVEREXPOSED

    flat_mid = np.full((240, 320, 3), 128, dtype=np.uint8)
    hf = mon.update(flat_mid, 1.0)
    assert hf.diagnostics.quality == FrameQuality.FLAT_SIGNAL


def test_low_contrast_detection() -> None:
    mon = EnvironmentMonitor(CameraConfig())
    y, x = np.mgrid[0:240, 0:320]
    pattern = ((x // 32) + (y // 32)) % 2
    img = np.where(pattern == 0, 110, 126)[..., None].repeat(3, axis=2).astype(np.uint8)
    h = mon.update(img, 0.0)
    assert h.diagnostics.quality == FrameQuality.LOW_CONTRAST
    assert h.warning != ""


def test_camera_freeze_detection_mad_and_recovery() -> None:
    mon = EnvironmentMonitor(CameraConfig(), freeze_timeout_s=2.0, freeze_mad_threshold=0.35)
    still = _textured_frame(130, shift=0)

    # First identical comparison at t=0.5 starts frozen timer
    assert not mon.update(still, 0.0).is_frozen
    assert not mon.update(still, 0.5).is_frozen
    assert not mon.update(still, 1.5).is_frozen
    hf = mon.update(still, 2.7)
    assert hf.is_frozen
    assert hf.diagnostics.quality == FrameQuality.FROZEN
    assert hf.frozen_duration_s >= 2.0
    assert hf.quality_score <= 0.1
    assert "frozen" in hf.warning.lower()

    # Live motion immediately clears frozen state
    moved = _textured_frame(130, shift=12)
    hr = mon.update(moved, 3.0)
    assert not hr.is_frozen
    assert hr.diagnostics.quality == FrameQuality.OK
