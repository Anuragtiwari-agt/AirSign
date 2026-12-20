"""Unit tests for CalibrationWorkflow."""

from __future__ import annotations

from airsign.core.config import CalibrationConfig
from airsign.core.enums import CalibrationStatus, FrameQuality, LightingCondition
from airsign.core.events import FrameDiagnostics, HeadPose, VisionObservation
from airsign.privacy.calibration import CalibrationWorkflow
from conftest import make_eyes, make_face


def _obs(
    ts: float,
    *,
    num_faces: int = 1,
    yaw: float = 3.0,
    pitch: float = -2.0,
    cx: float = 0.50,
    cy: float = 0.48,
    lum: float = 130.0,
    quality: FrameQuality = FrameQuality.OK,
) -> VisionObservation:
    faces = tuple(make_face(cx + i * 0.25, cy) for i in range(num_faces))
    diag = FrameDiagnostics(width=640, height=480, mean_luminance=lum, luminance_std=42.0, contrast_score=140.0, quality=quality)
    return VisionObservation(
        seq=int(ts * 10) + 1,
        ts_mono=ts,
        frame_width=640,
        frame_height=480,
        diagnostics=diag,
        faces=faces,
        face_ran=True,
        landmarker_ran=True,
        hands_ran=False,
        head_pose=HeadPose(yaw_deg=yaw, pitch_deg=pitch, roll_deg=0.5) if num_faces == 1 else None,
        eye_metrics=make_eyes(ear=0.29, iris_h=0.49, iris_v=0.51) if num_faces == 1 else None,
        face_landmarks_present=(num_faces == 1),
    )


def test_calibration_requires_single_face_and_completes_with_baseline() -> None:
    wf = CalibrationWorkflow(CalibrationConfig(target_samples=6, min_samples=4))
    wf.start(0.0)

    # Zero faces rejected
    p0 = wf.feed(_obs(0.1, num_faces=0), wall_ms=100)
    assert p0.status == CalibrationStatus.WAITING_FOR_SINGLE_FACE

    # Multiple faces rejected
    p2 = wf.feed(_obs(0.2, num_faces=2), wall_ms=200)
    assert p2.status == CalibrationStatus.WAITING_FOR_SINGLE_FACE
    assert "Multiple" in p2.message

    # Dark scene rejected
    pd = wf.feed(_obs(0.3, num_faces=1, lum=8.0, quality=FrameQuality.DARK_OR_COVERED), wall_ms=300)
    assert pd.lighting_condition == LightingCondition.DARK
    assert pd.samples_collected == 0

    # Feed 6 good off-center samples (tests camera alignment hint too!)
    prog = None
    for i in range(6):
        prog = wf.feed(_obs(1.0 + i * 0.1, cx=0.78, cy=0.48, yaw=4.0, pitch=-3.0), wall_ms=1000 + i * 100)

    assert prog is not None and prog.status == CalibrationStatus.COMPLETED
    assert prog.profile is not None
    assert prog.profile.calibrated is True
    assert abs(prog.profile.primary_cx - 0.78) < 0.01
    assert abs(prog.profile.base_yaw_deg - 4.0) < 0.1
    assert abs(prog.profile.base_pitch_deg - (-3.0)) < 0.1
    assert "camera slightly left" in prog.profile.camera_alignment_hint
    assert prog.profile.lighting_condition == LightingCondition.OPTIMAL


def test_calibration_fails_on_excessive_head_movement() -> None:
    wf = CalibrationWorkflow(CalibrationConfig(target_samples=6, min_samples=4, max_yaw_spread_deg=5.0))
    wf.start(0.0)
    prog = None
    for i in range(6):
        yaw = -25.0 if i % 2 == 0 else 25.0
        prog = wf.feed(_obs(0.1 * i, yaw=yaw), wall_ms=100 * i)
    assert prog is not None and prog.status == CalibrationStatus.FAILED
