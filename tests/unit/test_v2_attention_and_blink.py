"""Unit tests for AttentionAnalyzer (coarse gaze, blink rate, eye closure, UNCERTAIN)."""

from __future__ import annotations

from tests.conftest import make_calibration, make_eyes

from airsign.analysis.attention_analyzer import AttentionAnalyzer
from airsign.core.config import GazeConfig
from airsign.core.enums import FrameQuality, GazeDirection
from airsign.core.events import HeadPose


def test_blink_hysteresis_counting_and_bpm() -> None:
    cfg = GazeConfig(ear_closed_threshold=0.17, ear_blink_grace_s=0.45)
    analyzer = AttentionAnalyzer(cfg, make_calibration())
    pose = HeadPose(yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0)

    # Open eyes
    r0 = analyzer.update(ts_mono=0.0, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.28))
    assert r0.blink_count == 0
    assert r0.attention_score > 0.8

    # Blink #1: drop below 0.17 -> hover inside hysteresis band (0.19) -> reopen above 0.21
    analyzer.update(ts_mono=0.5, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.13))
    r_mid = analyzer.update(ts_mono=0.58, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.19))
    assert r_mid.is_blinking
    assert not r_mid.blink_detected
    r_open = analyzer.update(ts_mono=0.68, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.27))
    assert r_open.blink_detected
    assert r_open.blink_count == 1
    assert r_open.blinks_per_min > 0.0

    # Blink #2
    analyzer.update(ts_mono=2.0, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.12))
    r_open2 = analyzer.update(ts_mono=2.15, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.28))
    assert r_open2.blink_detected
    assert r_open2.blink_count == 2


def test_sustained_eye_closure_not_counted_as_blink_and_lowers_attention() -> None:
    cfg = GazeConfig(ear_closed_threshold=0.17, ear_blink_grace_s=0.45)
    analyzer = AttentionAnalyzer(cfg, make_calibration())
    pose = HeadPose(yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0)

    analyzer.update(ts_mono=0.0, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.12))
    r_closed = analyzer.update(ts_mono=0.9, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.12))
    assert r_closed.eyes_closed
    assert r_closed.eye_closure_duration_s >= 0.85
    assert r_closed.attention_score <= 0.30

    # Reopening after 0.9s (> max_blink_duration_s=0.60) does NOT increment blink_count
    r_reopen = analyzer.update(ts_mono=1.0, primary_face_present=True, head_pose=pose, eye_metrics=make_eyes(ear=0.28))
    assert r_reopen.blink_count == 0
    assert not r_reopen.eyes_closed


def test_frozen_and_dark_frames_return_uncertain() -> None:
    analyzer = AttentionAnalyzer(GazeConfig(), make_calibration())
    pose = HeadPose(yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0)
    eyes = make_eyes(ear=0.28)

    for q in (FrameQuality.FROZEN, FrameQuality.DARK_OR_COVERED, FrameQuality.OVEREXPOSED):
        res = analyzer.update(ts_mono=1.0, primary_face_present=True, head_pose=pose, eye_metrics=eyes, frame_quality=q)
        assert res.gaze.direction == GazeDirection.UNCERTAIN
        assert res.is_uncertain
        assert res.attention_score == 0.0
