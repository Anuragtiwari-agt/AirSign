"""Unit tests for calibration-driven FaceTracker."""

from __future__ import annotations

from airsign.core.config import FaceDetectionConfig
from airsign.core.enums import PrimaryTrackState
from airsign.privacy.face_tracker import FaceTracker
from conftest import make_calibration, make_face


def test_uncalibrated_does_not_assume_largest_face_is_primary() -> None:
    tracker = FaceTracker(FaceDetectionConfig(require_calibration_for_primary=True, absence_grace_s=1.0, extra_face_confirm_frames=2))
    sig = tracker.update((make_face(0.5, 0.5, 0.35, 0.45),), ts_mono=1.0)
    assert sig.state == PrimaryTrackState.UNCALIBRATED
    assert sig.calibrated is False
    assert sig.primary_present is False
    assert sig.primary_face is None
    assert sig.all_detected_count == 1
    assert sig.absence_confirmed is False

    # 0 faces (everyone left!) past grace MUST still trigger absence_confirmed even uncalibrated
    sig_grace = tracker.update((), ts_mono=1.5)
    assert sig_grace.state == PrimaryTrackState.GRACE
    assert sig_grace.absence_confirmed is False

    sig_away = tracker.update((), ts_mono=2.1)
    assert sig_away.state == PrimaryTrackState.LOST
    assert sig_away.absence_confirmed is True

    # 2+ faces MUST still trigger extra_face_confirmed even uncalibrated
    s1 = tracker.update((make_face(0.4, 0.5), make_face(0.75, 0.5)), ts_mono=3.0)
    assert s1.extra_face_confirmed is False
    s2 = tracker.update((make_face(0.4, 0.5), make_face(0.75, 0.5)), ts_mono=3.1)
    assert s2.extra_face_confirmed is True
    assert s2.absence_confirmed is False


def test_calibrated_primary_not_hijacked_by_larger_bystander() -> None:
    cal = make_calibration(cx=0.38, cy=0.50, w=0.18, h=0.26)
    tracker = FaceTracker(FaceDetectionConfig(extra_face_confirm_frames=2), calibration=cal)

    primary = make_face(0.39, 0.50, 0.18, 0.26, conf=0.92)
    bystander_big = make_face(0.75, 0.45, 0.30, 0.42, conf=0.96)

    sig1 = tracker.update((bystander_big, primary), ts_mono=1.0)
    assert sig1.state == PrimaryTrackState.TRACKED
    assert sig1.primary_face is not None
    assert abs(sig1.primary_face.box.cx - 0.39) < 0.01
    assert sig1.extra_face_count_raw == 1
    assert sig1.extra_face_confirmed is False  # needs 2 frames

    sig2 = tracker.update((bystander_big, primary), ts_mono=1.1)
    assert sig2.extra_face_confirmed is True


def test_tiny_background_face_filtered_as_non_threat() -> None:
    cal = make_calibration(cx=0.50, cy=0.48, w=0.24, h=0.34)
    tracker = FaceTracker(FaceDetectionConfig(extra_face_relative_area=0.20, extra_face_confirm_frames=1), calibration=cal)

    primary = make_face(0.50, 0.48, 0.24, 0.34)
    tiny_poster = make_face(0.85, 0.20, 0.04, 0.05)  # far smaller than 20% of primary area

    sig = tracker.update((primary, tiny_poster), ts_mono=1.0)
    assert sig.primary_present is True
    assert sig.extra_face_count_raw == 0
    assert sig.extra_face_confirmed is False


def test_temporary_face_loss_grace_then_confirmed_absence() -> None:
    cal = make_calibration()
    cfg = FaceDetectionConfig(absence_grace_s=1.5)
    tracker = FaceTracker(cfg, calibration=cal)

    # First frame sees primary
    tracker.update((make_face(0.50, 0.48),), ts_mono=0.0)

    # Gone for 0.8s -> GRACE (not confirmed absent yet)
    sig_grace = tracker.update((), ts_mono=0.8)
    assert sig_grace.state == PrimaryTrackState.GRACE
    assert sig_grace.absence_confirmed is False

    # Gone for 1.6s -> LOST (absence confirmed)
    sig_lost = tracker.update((), ts_mono=1.6)
    assert sig_lost.state == PrimaryTrackState.LOST
    assert sig_lost.absence_confirmed is True

    # Reappears -> TRACKED immediately
    sig_back = tracker.update((make_face(0.50, 0.48),), ts_mono=1.8)
    assert sig_back.state == PrimaryTrackState.TRACKED
    assert sig_back.absence_confirmed is False
