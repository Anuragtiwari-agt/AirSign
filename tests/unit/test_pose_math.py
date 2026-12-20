"""Unit tests for head-pose Euler math, EAR, and iris ratios."""

from __future__ import annotations

from dataclasses import dataclass

from airsign.vision.pose_math import (
    compute_ear,
    extract_eye_metrics,
    rotation_matrix_to_euler_deg,
)
from conftest import rotation_matrix_euler


@dataclass
class _Lm:
    x: float
    y: float
    z: float = 0.0


def test_rotation_matrix_to_euler_roundtrip() -> None:
    for yaw, pitch, roll in ((0, 0, 0), (25, 0, 0), (-30, 0, 0), (0, 18, 0), (0, -22, 0), (15, -10, 8)):
        rot = rotation_matrix_euler(yaw, pitch, roll)
        oy, op, oroll = rotation_matrix_to_euler_deg(rot)
        assert abs(oy - yaw) < 0.2
        assert abs(op - pitch) < 0.2
        assert abs(oroll - roll) < 0.2


def test_compute_ear_open_vs_closed() -> None:
    open_eye = [(0.0, 0.5), (0.3, 0.3), (0.7, 0.3), (1.0, 0.5), (0.7, 0.7), (0.3, 0.7)]
    closed_eye = [(0.0, 0.5), (0.3, 0.48), (0.7, 0.48), (1.0, 0.5), (0.7, 0.52), (0.3, 0.52)]
    assert compute_ear(open_eye) is not None and compute_ear(open_eye) > 0.35
    assert compute_ear(closed_eye) is not None and compute_ear(closed_eye) < 0.06


def test_extract_eye_metrics_iris_centered() -> None:
    lms = [_Lm(0.5, 0.5) for _ in range(478)]
    # Left eye horizontal corners
    lms[33] = _Lm(0.30, 0.40)
    lms[133] = _Lm(0.40, 0.40)
    lms[159] = _Lm(0.35, 0.38)
    lms[145] = _Lm(0.35, 0.42)
    lms[468] = _Lm(0.35, 0.40)  # dead center
    # Right eye horizontal corners
    lms[362] = _Lm(0.60, 0.40)
    lms[263] = _Lm(0.70, 0.40)
    lms[386] = _Lm(0.65, 0.38)
    lms[374] = _Lm(0.65, 0.42)
    lms[473] = _Lm(0.67, 0.40)  # shifted right (ratio 0.7)

    metrics = extract_eye_metrics(lms)
    assert metrics.left_iris_h_ratio is not None and abs(metrics.left_iris_h_ratio - 0.50) < 0.02
    assert metrics.right_iris_h_ratio is not None and abs(metrics.right_iris_h_ratio - 0.70) < 0.02
    assert metrics.mean_iris_h_ratio is not None and abs(metrics.mean_iris_h_ratio - 0.60) < 0.02
