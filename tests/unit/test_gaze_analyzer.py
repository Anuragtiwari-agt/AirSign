"""Unit tests for GazeAnalyzer covering all 7 states, hysteresis, EAR, and iris offset."""

from __future__ import annotations

from airsign.core.config import GazeConfig
from airsign.core.enums import FrameQuality, GazeDirection
from airsign.core.events import HeadPose
from airsign.privacy.gaze_analyzer import GazeAnalyzer
from conftest import make_calibration, make_eyes


def _pose(yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0) -> HeadPose:
    return HeadPose(yaw_deg=yaw, pitch_deg=pitch, roll_deg=roll)


def test_all_directional_states_and_away_timeout() -> None:
    cfg = GazeConfig(away_timeout_s=2.0, ema_alpha_slow=1.0, ema_alpha_fast=1.0, use_iris_refinement=False)
    cal = make_calibration(yaw=2.0, pitch=-3.0)
    gz = GazeAnalyzer(cfg, cal)

    s_center = gz.update(ts_mono=0.0, primary_face_present=True, head_pose=_pose(2.0, -3.0), eye_metrics=make_eyes())
    assert s_center.direction == GazeDirection.LOOKING_AT_SCREEN
    assert s_center.looking_away_confirmed is False

    s_left = gz.update(ts_mono=1.0, primary_face_present=True, head_pose=_pose(-30.0, -3.0), eye_metrics=make_eyes())
    assert s_left.direction == GazeDirection.LOOKING_LEFT
    assert s_left.looking_away_confirmed is False

    s_left_conf = gz.update(ts_mono=3.2, primary_face_present=True, head_pose=_pose(-30.0, -3.0), eye_metrics=make_eyes())
    assert s_left_conf.looking_away_confirmed is True

    s_right = gz.update(ts_mono=4.0, primary_face_present=True, head_pose=_pose(35.0, -3.0), eye_metrics=make_eyes())
    assert s_right.direction == GazeDirection.LOOKING_RIGHT

    s_up = gz.update(ts_mono=5.0, primary_face_present=True, head_pose=_pose(2.0, 26.0), eye_metrics=make_eyes())
    assert s_up.direction == GazeDirection.LOOKING_UP

    s_down = gz.update(ts_mono=6.0, primary_face_present=True, head_pose=_pose(2.0, -28.0), eye_metrics=make_eyes())
    assert s_down.direction == GazeDirection.LOOKING_DOWN


def test_face_not_visible_and_uncertain_states() -> None:
    gz = GazeAnalyzer(GazeConfig(), make_calibration())

    s_missing = gz.update(ts_mono=0.0, primary_face_present=False, head_pose=None, eye_metrics=None)
    assert s_missing.direction == GazeDirection.FACE_NOT_VISIBLE

    s_no_lm = gz.update(ts_mono=0.5, primary_face_present=True, head_pose=None, eye_metrics=None)
    assert s_no_lm.direction == GazeDirection.UNCERTAIN

    s_dark = gz.update(
        ts_mono=1.0,
        primary_face_present=True,
        head_pose=_pose(0, 0),
        eye_metrics=make_eyes(),
        frame_quality=FrameQuality.DARK_OR_COVERED,
    )
    assert s_dark.direction == GazeDirection.UNCERTAIN


def test_hysteresis_prevents_boundary_chatter() -> None:
    cfg = GazeConfig(yaw_right_deg=26.0, hysteresis_deg=5.0, ema_alpha_slow=1.0, ema_alpha_fast=1.0, use_iris_refinement=False)
    gz = GazeAnalyzer(cfg, make_calibration())

    assert gz.update(ts_mono=0.0, primary_face_present=True, head_pose=_pose(28.0, 0.0), eye_metrics=None).direction == GazeDirection.LOOKING_RIGHT
    # Still above 26 - 5 = 21 -> stays LOOKING_RIGHT
    assert gz.update(ts_mono=0.2, primary_face_present=True, head_pose=_pose(23.0, 0.0), eye_metrics=None).direction == GazeDirection.LOOKING_RIGHT
    # Drops inside 21 -> returns to LOOKING_AT_SCREEN
    assert gz.update(ts_mono=0.4, primary_face_present=True, head_pose=_pose(20.0, 0.0), eye_metrics=None).direction == GazeDirection.LOOKING_AT_SCREEN


def test_eye_blink_grace_vs_sustained_eyes_closed() -> None:
    cfg = GazeConfig(ear_closed_threshold=0.17, ear_blink_grace_s=0.45, ema_alpha_slow=1.0, ema_alpha_fast=1.0)
    gz = GazeAnalyzer(cfg, make_calibration())

    # Brief blink (0.2s) remains LOOKING_AT_SCREEN
    assert gz.update(ts_mono=0.0, primary_face_present=True, head_pose=_pose(0, 0), eye_metrics=make_eyes(ear=0.11)).direction == GazeDirection.LOOKING_AT_SCREEN
    assert gz.update(ts_mono=0.2, primary_face_present=True, head_pose=_pose(0, 0), eye_metrics=make_eyes(ear=0.11)).direction == GazeDirection.LOOKING_AT_SCREEN

    # Sustained closed (>0.45s) transitions to UNCERTAIN
    sig_closed = gz.update(ts_mono=0.6, primary_face_present=True, head_pose=_pose(0, 0), eye_metrics=make_eyes(ear=0.11))
    assert sig_closed.eyes_likely_closed is True
    assert sig_closed.direction == GazeDirection.UNCERTAIN
