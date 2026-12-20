"""Unit tests for FaceTrackerV2 (persistent IDs, ENTER/EXIT) & shoulder_surf."""

from __future__ import annotations

from tests.conftest import make_calibration, make_face

from airsign.core.config import FaceDetectionConfig
from airsign.core.enums import FaceEventKind, ObserverViewingLikelihood, PrimaryTrackState
from airsign.core.events import NormalizedBox, RawFaceDetection
from airsign.tracking.face_tracker_v2 import FaceTrackerV2, PersistentFaceSnapshot
from airsign.tracking.shoulder_surf import estimate_observer_orientation


def _face_with_kps(
    cx: float,
    cy: float,
    w: float = 0.22,
    h: float = 0.30,
    conf: float = 0.90,
    nose_dx: float = 0.0,
) -> RawFaceDetection:
    # Eyes spaced symmetrically around cx, nose shifted by nose_dx
    eye_half = 0.04
    kps = (
        (cx - eye_half, cy - 0.03),
        (cx + eye_half, cy - 0.03),
        (cx + nose_dx, cy + 0.01),
        (cx, cy + 0.06),
        (cx - 0.08, cy),
        (cx + 0.08, cy),
    )
    return RawFaceDetection(box=NormalizedBox(cx=cx, cy=cy, w=w, h=h), confidence=conf, keypoints=kps)


def test_persistent_secondary_id_avoids_recounting_and_emits_enter_exit() -> None:
    cfg = FaceDetectionConfig(extra_face_confirm_frames=2, extra_face_clear_frames=2)
    tracker = FaceTrackerV2(
        cfg,
        make_calibration(cx=0.35, cy=0.50),
        secondary_exit_grace_s=0.6,
        enter_confirm_frames=2,
    )
    primary = make_face(0.35, 0.50)

    # Frame 1: visitor enters (not emitted yet until enter_confirm_frames=2)
    r1 = tracker.update((primary, make_face(0.72, 0.45, 0.18, 0.25)), ts_mono=0.0)
    assert r1.primary_present
    assert len(r1.secondary_tracks) == 1
    sid = r1.secondary_tracks[0].track_id
    assert sid >= 2
    assert r1.total_unique_secondary_visitors == 0

    # Frame 2: same visitor shifts slightly -> SAME persistent ID, ENTER emitted once
    r2 = tracker.update((primary, make_face(0.75, 0.46, 0.18, 0.25)), ts_mono=0.1)
    assert r2.secondary_tracks[0].track_id == sid
    assert r2.total_unique_secondary_visitors == 1
    assert any(e.kind == FaceEventKind.ENTER and e.track_id == sid for e in r2.events)

    # Frame 3: moves again -> still SAME ID, still 1 unique visitor
    r3 = tracker.update((primary, make_face(0.78, 0.46, 0.18, 0.25)), ts_mono=0.2)
    assert r3.secondary_tracks[0].track_id == sid
    assert r3.total_unique_secondary_visitors == 1
    assert r3.additional_face_confirmed
    assert not any(e.kind == FaceEventKind.ENTER for e in r3.events)

    # Visitor absent briefly (< grace) -> no EXIT yet
    r4 = tracker.update((primary,), ts_mono=0.4)
    assert not any(e.kind == FaceEventKind.EXIT for e in r4.events)

    # Visitor absent past grace -> EXIT emitted
    r5 = tracker.update((primary,), ts_mono=1.0)
    assert any(e.kind == FaceEventKind.EXIT and e.track_id == sid for e in r5.events)
    assert not r5.additional_face_confirmed


def test_uncalibrated_never_promotes_primary_but_detects_0_and_2_plus() -> None:
    cfg = FaceDetectionConfig(absence_grace_s=1.0, extra_face_confirm_frames=2)
    tracker = FaceTrackerV2(cfg)

    r1 = tracker.update((make_face(0.5, 0.5),), ts_mono=0.0)
    assert r1.state == PrimaryTrackState.UNCALIBRATED
    assert not r1.primary_present
    assert not r1.additional_face_confirmed
    assert not r1.absence_confirmed
    # A lone uncalibrated user must NOT be counted as an extra visitor
    r1b = tracker.update((make_face(0.5, 0.5),), ts_mono=0.1)
    assert r1b.total_unique_secondary_visitors == 0

    # 2 faces while uncalibrated still triggers extra face
    tracker.update((make_face(0.3, 0.5), make_face(0.75, 0.45)), ts_mono=0.2)
    r2 = tracker.update((make_face(0.3, 0.5), make_face(0.75, 0.45)), ts_mono=0.3)
    assert r2.additional_face_confirmed
    assert r2.total_unique_secondary_visitors >= 1

    # 0 faces past grace confirms absence
    tracker.update((), ts_mono=1.0)
    r3 = tracker.update((), ts_mono=2.2)
    assert r3.absence_confirmed
    assert r3.state == PrimaryTrackState.LOST


def test_largest_face_is_not_assumed_primary_when_calibrated() -> None:
    tracker = FaceTrackerV2(FaceDetectionConfig(), make_calibration(cx=0.35, cy=0.50, w=0.18, h=0.24))
    primary_small = make_face(0.35, 0.50, w=0.18, h=0.24)
    intruder_huge = make_face(0.75, 0.48, w=0.32, h=0.44)

    res = tracker.update((intruder_huge, primary_small), ts_mono=0.0)
    assert res.primary_track is not None
    assert abs(res.primary_track.box.cx - 0.35) < 0.05
    assert len(res.secondary_tracks) == 1
    assert abs(res.secondary_tracks[0].box.cx - 0.75) < 0.05


def test_observer_orientation_facing_vs_turned_away_and_disclaimer() -> None:
    primary = PersistentFaceSnapshot(
        track_id=1,
        box=NormalizedBox(cx=0.40, cy=0.50, w=0.22, h=0.30),
        confidence=0.95,
        keypoints=(),
        is_primary=True,
        visible_duration_s=5.0,
        seen_frames=50,
    )
    facing_det = _face_with_kps(0.62, 0.48, w=0.22, h=0.30, conf=0.92, nose_dx=0.0)
    facing_snap = PersistentFaceSnapshot(
        track_id=2,
        box=facing_det.box,
        confidence=0.92,
        keypoints=facing_det.keypoints,
        is_primary=False,
        visible_duration_s=1.0,
        seen_frames=10,
    )
    away_det = _face_with_kps(0.88, 0.35, w=0.10, h=0.12, conf=0.80, nose_dx=0.035)
    away_snap = PersistentFaceSnapshot(
        track_id=3,
        box=away_det.box,
        confidence=0.80,
        keypoints=away_det.keypoints,
        is_primary=False,
        visible_duration_s=1.0,
        seen_frames=10,
    )

    a_facing = estimate_observer_orientation(facing_snap, primary)
    a_away = estimate_observer_orientation(away_snap, primary)

    assert a_facing.approx_viewing_direction == "TOWARD_CAMERA"
    assert a_facing.likelihood == ObserverViewingLikelihood.ELEVATED
    assert a_away.approx_viewing_direction == "RIGHT"
    assert a_facing.score > a_away.score
    assert "does not prove" in a_facing.note.lower()
