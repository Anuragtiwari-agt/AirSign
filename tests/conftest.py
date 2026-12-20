"""Shared pytest fixtures for AirSign Phase 2 vision & privacy tests."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from airsign.core.events import (
    CalibrationProfile,
    EyeMetrics,
    NormalizedBox,
    Point3D,
    RawFaceDetection,
    RawHandDetection,
)


def make_face(cx: float, cy: float, w: float = 0.22, h: float = 0.30, conf: float = 0.90) -> RawFaceDetection:
    return RawFaceDetection(box=NormalizedBox(cx=cx, cy=cy, w=w, h=h), confidence=conf)


def make_calibration(
    cx: float = 0.50,
    cy: float = 0.48,
    w: float = 0.22,
    h: float = 0.30,
    yaw: float = 0.0,
    pitch: float = 0.0,
    iris_h: float = 0.50,
    iris_v: float = 0.50,
) -> CalibrationProfile:
    return CalibrationProfile(
        calibrated=True,
        primary_cx=cx,
        primary_cy=cy,
        primary_w=w,
        primary_h=h,
        primary_area=w * h,
        base_yaw_deg=yaw,
        base_pitch_deg=pitch,
        base_roll_deg=0.0,
        base_iris_h_ratio=iris_h,
        base_iris_v_ratio=iris_v,
        base_ear=0.28,
        sample_count=20,
        calibrated_at_wall_ms=1_700_000_000_000,
    )


def make_eyes(ear: float = 0.28, iris_h: float = 0.50, iris_v: float = 0.50) -> EyeMetrics:
    return EyeMetrics(
        left_ear=ear,
        right_ear=ear,
        mean_ear=ear,
        left_iris_h_ratio=iris_h,
        right_iris_h_ratio=iris_h,
        left_iris_v_ratio=iris_v,
        right_iris_v_ratio=iris_v,
        mean_iris_h_ratio=iris_h,
        mean_iris_v_ratio=iris_v,
    )


def make_open_palm_hand(
    *,
    wrist_x: float = 0.5,
    wrist_y: float = 0.72,
    scale: float = 1.0,
    confidence: float = 0.92,
    upright: bool = True,
    spread: float = 1.0,
) -> RawHandDetection:
    """Build a realistic 21-point normalized open-palm hand landmark fixture."""
    sign = 1.0 if upright else -1.0

    def p(dx: float, dy: float) -> Point3D:
        return Point3D(x=wrist_x + dx * scale, y=wrist_y + dy * scale * sign, z=0.0)

    pts = [
        p(0.00, 0.00),                          # 0 wrist
        # Thumb (1..4) extended out to left
        p(-0.05, -0.04),
        p(-0.10, -0.09),
        p(-0.14 * spread, -0.14),
        p(-0.19 * spread, -0.18),
        # Index (5..8)
        p(-0.055 * spread, -0.15),
        p(-0.068 * spread, -0.22),
        p(-0.078 * spread, -0.28),
        p(-0.088 * spread, -0.34),
        # Middle (9..12)
        p(0.00, -0.16),
        p(0.00, -0.24),
        p(0.00, -0.31),
        p(0.00, -0.37),
        # Ring (13..16)
        p(0.050 * spread, -0.15),
        p(0.062 * spread, -0.22),
        p(0.072 * spread, -0.28),
        p(0.082 * spread, -0.34),
        # Pinky (17..20)
        p(0.095 * spread, -0.12),
        p(0.115 * spread, -0.18),
        p(0.132 * spread, -0.23),
        p(0.148 * spread, -0.28),
    ]
    return RawHandDetection(landmarks=tuple(pts), handedness="Right", confidence=confidence)


def make_closed_fist_hand(confidence: float = 0.90) -> RawHandDetection:
    wrist_x, wrist_y = 0.5, 0.72

    def p(dx: float, dy: float) -> Point3D:
        return Point3D(x=wrist_x + dx, y=wrist_y + dy, z=0.0)

    pts = [
        p(0.00, 0.00),
        p(-0.04, -0.03), p(-0.06, -0.07), p(-0.04, -0.10), p(-0.01, -0.10),
        p(-0.05, -0.14), p(-0.05, -0.19), p(-0.04, -0.14), p(-0.04, -0.11),
        p(0.00, -0.15),  p(0.00, -0.20),  p(0.00, -0.14),  p(0.00, -0.11),
        p(0.05, -0.14),  p(0.05, -0.19),  p(0.04, -0.14),  p(0.04, -0.11),
        p(0.09, -0.12),  p(0.09, -0.16),  p(0.07, -0.13),  p(0.06, -0.10),
    ]
    return RawHandDetection(landmarks=tuple(pts), handedness="Right", confidence=confidence)


def rotation_matrix_euler(yaw_deg: float, pitch_deg: float, roll_deg: float) -> np.ndarray:
    """Create 3x3 rotation matrix R = Rz(roll) @ Ry(yaw) @ Rx(pitch)."""
    y = math.radians(yaw_deg)
    p = math.radians(pitch_deg)
    r = math.radians(roll_deg)

    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return rz @ ry @ rx


class FakeCameraSource:
    """Deterministic fake CameraSource supporting scripted disconnects and recovery."""

    def __init__(self, frame: Any | None = None, fail_open_count: int = 0, fail_read_after: int | None = None) -> None:
        self._frame = frame if frame is not None else np.full((240, 320, 3), 128, dtype=np.uint8)
        self._fail_open_remaining = fail_open_count
        self._fail_read_after = fail_read_after
        self._read_count = 0
        self._opened = False
        self.open_calls = 0
        self.release_calls = 0

    def list_devices(self) -> list[Any]:
        return []

    def open(self, device_index: int, width: int, height: int, fps: int) -> bool:
        self.open_calls += 1
        if self._fail_open_remaining > 0:
            self._fail_open_remaining -= 1
            return False
        self._opened = True
        self._read_count = 0
        return True

    def read(self) -> tuple[bool, Any]:
        if not self._opened:
            return False, None
        self._read_count += 1
        if self._fail_read_after is not None and self._read_count > self._fail_read_after:
            return False, None
        return True, self._frame.copy()

    def is_opened(self) -> bool:
        return self._opened

    def get_properties(self) -> tuple[int, int, float]:
        h, w = self._frame.shape[:2]
        return w, h, 15.0

    def release(self) -> None:
        if self._opened:
            self.release_calls += 1
        self._opened = False


@pytest.fixture
def sample_bgr() -> np.ndarray:
    return np.full((240, 320, 3), 128, dtype=np.uint8)
