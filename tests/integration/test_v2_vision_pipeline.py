"""Integration test: end-to-end synthetic scenario across all AirSign 2.0 vision modules."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from tests.conftest import make_eyes, make_face, make_open_palm_hand

from airsign.analysis.attention_analyzer import AttentionAnalyzer
from airsign.analysis.gesture_recognizer_v2 import GestureConfigV2, GestureRecognizerV2
from airsign.core.config import VisionConfig
from airsign.core.enums import (
    CalibrationStatus,
    FaceEventKind,
    FrameQuality,
    GazeDirection,
    GestureType,
)
from airsign.core.events import FrameDiagnostics, HeadPose, VisionObservation
from airsign.tracking.calibration_v2 import CalibrationWorkflowV2
from airsign.tracking.face_tracker_v2 import FaceTrackerV2
from airsign.tracking.shoulder_surf import estimate_observer_orientation
from airsign.vision.frame_quality import EnvironmentMonitor


def _textured(shift: int) -> np.ndarray:
    y, x = np.mgrid[0:240, 0:320]
    pattern = ((x + shift * 7) // 24 + (y + shift * 3) // 24) % 2
    img = np.where(pattern == 0, 75, 185)
    return img[..., None].repeat(3, axis=2).astype(np.uint8)


def test_v2_end_to_end_synthetic_scenario_and_zero_saved_frames(tmp_path: Path) -> None:
    cfg = VisionConfig()
    env_mon = EnvironmentMonitor(cfg.camera, freeze_timeout_s=1.0, obstruction_timeout_s=1.0)
    cal_wf = CalibrationWorkflowV2(cfg.calibration_cfg)

    # 1. Calibrate single user with normal pose + lighting baseline
    cal_wf.start(ts_mono=0.0)
    prog = None
    for i in range(25):
        t = i * 0.1
        frame = _textured(i + 1)
        health = env_mon.update(frame, t)
        obs = VisionObservation(
            seq=i,
            ts_mono=t,
            frame_width=320,
            frame_height=240,
            diagnostics=health.diagnostics,
            faces=(make_face(0.42, 0.50),),
            face_ran=True,
            landmarker_ran=True,
            hands_ran=False,
            head_pose=HeadPose(yaw_deg=2.0, pitch_deg=-1.0, roll_deg=0.0),
            eye_metrics=make_eyes(ear=0.28),
            face_landmarks_present=True,
        )
        prog = cal_wf.feed(obs, wall_ms=1_700_000_000_000 + i * 100)
        if prog.status == CalibrationStatus.COMPLETED:
            break

    assert prog is not None and prog.status == CalibrationStatus.COMPLETED
    assert cal_wf.last_baseline is not None
    baseline_path = tmp_path / "baseline.json"
    CalibrationWorkflowV2.save_baseline_json(cal_wf.last_baseline, baseline_path)
    loaded = CalibrationWorkflowV2.load_baseline_json(baseline_path)
    assert loaded.profile.calibrated
    assert loaded.alignment_ok

    # 2. Wire tracker + observer estimator + attention + gesture recognizer
    tracker = FaceTrackerV2(cfg.face, loaded.profile, enter_confirm_frames=2, secondary_exit_grace_s=0.5)
    attention = AttentionAnalyzer(cfg.gaze, loaded.profile)
    gestures = GestureRecognizerV2(GestureConfigV2(dwell_time_s=0.25, cooldown_s=1.0))

    # Primary alone looking at screen
    t = 5.0
    h = env_mon.update(_textured(100), t)
    tr = tracker.update((make_face(0.42, 0.50),), t)
    att = attention.update(ts_mono=t, primary_face_present=tr.primary_present, head_pose=HeadPose(2.0, -1.0, 0.0), eye_metrics=make_eyes(0.28), frame_quality=h.diagnostics.quality)
    assert tr.primary_present
    assert att.gaze.direction == GazeDirection.LOOKING_AT_SCREEN
    assert att.attention_score > 0.8

    # Secondary visitor enters & persists
    events_seen = []
    for k in range(3):
        t = 5.2 + k * 0.1
        h = env_mon.update(_textured(101 + k), t)
        tr = tracker.update((make_face(0.42, 0.50), make_face(0.75, 0.46, 0.18, 0.25)), t)
        events_seen.extend(tr.events)
    assert any(e.kind == FaceEventKind.ENTER and not e.is_primary for e in events_seen)
    assert tr.additional_face_confirmed
    assert len(tr.secondary_tracks) == 1
    obs_est = estimate_observer_orientation(tr.secondary_tracks[0], tr.primary_track)
    assert obs_est.score > 0.0

    # Frozen frame triggers UNCERTAIN attention (1st frame sets prev, 2nd starts timer, 3rd exceeds timeout)
    frozen_frame = _textured(200)
    env_mon.update(frozen_frame, 6.0)
    env_mon.update(frozen_frame, 6.2)
    hf = env_mon.update(frozen_frame, 7.5)
    assert hf.diagnostics.quality == FrameQuality.FROZEN
    att_f = attention.update(ts_mono=7.5, primary_face_present=True, head_pose=HeadPose(2.0, -1.0, 0.0), eye_metrics=make_eyes(0.28), frame_quality=hf.diagnostics.quality)
    assert att_f.gaze.direction == GazeDirection.UNCERTAIN
    assert att_f.is_uncertain

    # Open palm gesture triggers
    gestures.update((make_open_palm_hand(),), 8.0)
    gr = gestures.update((make_open_palm_hand(),), 8.3)
    assert gr.gesture == GestureType.OPEN_PALM
    assert gr.triggered

    # Zero media/image files persisted
    assert not list(tmp_path.glob("*.png"))
    assert not list(tmp_path.glob("*.jpg"))
    assert not list(tmp_path.glob("*.mp4"))
    _ = FrameDiagnostics  # keeps import verified
