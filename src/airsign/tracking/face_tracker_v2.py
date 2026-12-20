"""AirSign 2.0 multi-face tracker with persistent ephemeral IDs & Entry/Exit events.

Avoids repeatedly counting the same person across frames using temporal IoU +
centroid matching with short exit grace. Never assumes the largest face is
the primary user; anchors to CalibrationProfile while still flagging
unambiguous 0-face (away) and 2+ face (potential observer) scenarios.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from airsign.core.config import FaceDetectionConfig
from airsign.core.enums import FaceEventKind, PrimaryTrackState
from airsign.core.events import (
    CalibrationProfile,
    NormalizedBox,
    RawFaceDetection,
)
from airsign.privacy.face_tracker import box_iou, center_distance


@dataclass(frozen=True, slots=True)
class FaceEntryExitEvent:
    track_id: int
    kind: FaceEventKind
    is_primary: bool
    ts_mono: float
    duration_s: float
    confidence: float


@dataclass(slots=True)
class _ActiveTrack:
    track_id: int
    box: NormalizedBox
    confidence: float
    peak_confidence: float
    keypoints: tuple[tuple[float, float], ...]
    entered_ts: float
    last_seen_ts: float
    seen_frames: int
    is_primary: bool
    enter_emitted: bool = False


@dataclass(frozen=True, slots=True)
class PersistentFaceSnapshot:
    track_id: int
    box: NormalizedBox
    confidence: float
    keypoints: tuple[tuple[float, float], ...]
    is_primary: bool
    visible_duration_s: float
    seen_frames: int


@dataclass(frozen=True, slots=True)
class TrackingResultV2:
    ts_mono: float
    state: PrimaryTrackState
    calibrated: bool
    primary_present: bool
    primary_track: PersistentFaceSnapshot | None
    secondary_tracks: tuple[PersistentFaceSnapshot, ...]
    all_visible_count: int
    additional_face_confirmed: bool
    absence_confirmed: bool
    loss_duration_s: float
    total_unique_secondary_visitors: int
    events: tuple[FaceEntryExitEvent, ...]


class FaceTrackerV2:
    """Temporal multi-face tracker emitting stable IDs and ENTER/EXIT lifecycle events."""

    def __init__(
        self,
        config: FaceDetectionConfig | None = None,
        calibration: CalibrationProfile | None = None,
        *,
        secondary_exit_grace_s: float = 0.8,
        secondary_match_dist: float = 0.24,
        enter_confirm_frames: int = 2,
    ) -> None:
        self._cfg = config if config is not None else FaceDetectionConfig()
        self._cal = calibration if calibration is not None else CalibrationProfile()
        self._secondary_exit_grace_s = secondary_exit_grace_s
        self._secondary_match_dist = secondary_match_dist
        self._enter_confirm_frames = max(1, enter_confirm_frames)

        self._anchor_box = self._make_anchor(self._cal)
        self._primary_track: _ActiveTrack | None = None
        self._secondary_tracks: dict[int, _ActiveTrack] = {}
        self._next_track_id: int = 2
        self._unique_visitors: int = 0
        self._last_primary_seen_ts: float | None = None
        self._extra_confirm_streak: int = 0
        self._extra_clear_streak: int = 0
        self._extra_confirmed: bool = False

    @staticmethod
    def _make_anchor(cal: CalibrationProfile) -> NormalizedBox | None:
        if not cal.calibrated:
            return None
        return NormalizedBox(cx=cal.primary_cx, cy=cal.primary_cy, w=cal.primary_w, h=cal.primary_h)

    def apply_calibration(self, calibration: CalibrationProfile) -> None:
        self._cal = calibration
        self._anchor_box = self._make_anchor(calibration)
        self.reset()

    def reset(self) -> None:
        self._primary_track = None
        self._secondary_tracks.clear()
        self._last_primary_seen_ts = None
        self._extra_confirm_streak = 0
        self._extra_clear_streak = 0
        self._extra_confirmed = False

    def _ema_box(self, prev: NormalizedBox, curr: NormalizedBox) -> NormalizedBox:
        a = self._cfg.track_ema_alpha
        return NormalizedBox(
            cx=a * curr.cx + (1.0 - a) * prev.cx,
            cy=a * curr.cy + (1.0 - a) * prev.cy,
            w=a * curr.w + (1.0 - a) * prev.w,
            h=a * curr.h + (1.0 - a) * prev.h,
        )

    def _primary_score(self, det: RawFaceDetection, ref: NormalizedBox) -> float:
        dist = center_distance(det.box, ref)
        if dist > self._cfg.max_center_distance:
            return 0.0
        area_ratio = det.box.area / max(ref.area, 1e-6)
        if area_ratio < self._cfg.scale_ratio_min or area_ratio > self._cfg.scale_ratio_max:
            return 0.0
        iou = box_iou(det.box, ref)
        dist_s = max(0.0, 1.0 - dist / max(self._cfg.max_center_distance, 1e-6))
        scale_s = min(area_ratio, 1.0 / area_ratio)
        return 0.45 * iou + 0.25 * dist_s + 0.20 * scale_s + 0.10 * det.confidence

    def _match_secondary(self, det: RawFaceDetection, matched_ids: set[int]) -> int | None:
        best_id: int | None = None
        best_score = 0.0
        for tid, trk in self._secondary_tracks.items():
            if tid in matched_ids:
                continue
            dist = center_distance(det.box, trk.box)
            iou = box_iou(det.box, trk.box)
            if dist > self._secondary_match_dist and iou < 0.15:
                continue
            score = 0.55 * iou + 0.45 * max(0.0, 1.0 - dist / max(self._secondary_match_dist, 1e-6))
            if score > best_score:
                best_score = score
                best_id = tid
        return best_id

    def update(self, detections: tuple[RawFaceDetection, ...], ts_mono: float) -> TrackingResultV2:
        events: list[FaceEntryExitEvent] = []
        valid = [d for d in detections if d.confidence >= min(self._cfg.min_detection_confidence, self._cfg.extra_face_min_confidence)]

        primary_idx: int | None = None
        if self._cal.calibrated and self._anchor_box is not None:
            ref = self._primary_track.box if self._primary_track is not None else self._anchor_box
            best_score = 0.0
            for i, det in enumerate(valid):
                if det.confidence < self._cfg.min_detection_confidence:
                    continue
                sc = self._primary_score(det, ref)
                if sc > best_score:
                    best_score = sc
                    primary_idx = i
            if best_score < self._cfg.match_score_threshold:
                primary_idx = None

        # Update primary track lifecycle
        primary_snap: PersistentFaceSnapshot | None = None
        if primary_idx is not None:
            det = valid[primary_idx]
            if self._primary_track is None:
                self._primary_track = _ActiveTrack(
                    track_id=1,
                    box=det.box,
                    confidence=det.confidence,
                    peak_confidence=det.confidence,
                    keypoints=det.keypoints,
                    entered_ts=ts_mono,
                    last_seen_ts=ts_mono,
                    seen_frames=1,
                    is_primary=True,
                    enter_emitted=True,
                )
                events.append(FaceEntryExitEvent(1, FaceEventKind.ENTER, True, ts_mono, 0.0, det.confidence))
            else:
                t = self._primary_track
                t.box = self._ema_box(t.box, det.box)
                t.confidence = det.confidence
                t.peak_confidence = max(t.peak_confidence, det.confidence)
                t.keypoints = det.keypoints
                t.last_seen_ts = ts_mono
                t.seen_frames += 1

            self._last_primary_seen_ts = ts_mono
            t = self._primary_track
            primary_snap = PersistentFaceSnapshot(
                track_id=1,
                box=t.box,
                confidence=t.confidence,
                keypoints=t.keypoints,
                is_primary=True,
                visible_duration_s=round(max(0.0, ts_mono - t.entered_ts), 2),
                seen_frames=t.seen_frames,
            )
            state = PrimaryTrackState.TRACKED
            loss_dur = 0.0
            absence_confirmed = False
        elif self._cal.calibrated:
            if self._last_primary_seen_ts is None:
                self._last_primary_seen_ts = ts_mono
            loss_dur = max(0.0, ts_mono - self._last_primary_seen_ts)
            absence_confirmed = loss_dur >= self._cfg.absence_grace_s
            state = PrimaryTrackState.LOST if absence_confirmed else PrimaryTrackState.GRACE
            if absence_confirmed and self._primary_track is not None:
                t = self._primary_track
                events.append(
                    FaceEntryExitEvent(1, FaceEventKind.EXIT, True, ts_mono, max(0.0, ts_mono - t.entered_ts), t.peak_confidence)
                )
                self._primary_track = None
        else:
            # Uncalibrated: never auto-promote single face to primary, but detect 0-face away!
            if len(valid) == 0:
                if self._last_primary_seen_ts is None:
                    self._last_primary_seen_ts = ts_mono
                loss_dur = max(0.0, ts_mono - self._last_primary_seen_ts)
                absence_confirmed = loss_dur >= self._cfg.absence_grace_s
                state = PrimaryTrackState.LOST if absence_confirmed else PrimaryTrackState.GRACE
            else:
                self._last_primary_seen_ts = ts_mono
                loss_dur = 0.0
                absence_confirmed = False
                state = PrimaryTrackState.UNCALIBRATED

        # Remaining detections -> filter tiny distant posters & match persistent secondary IDs
        ref_area = primary_snap.box.area if primary_snap is not None else (self._cal.primary_area if self._cal.calibrated else 0.06)
        min_extra_area = self._cfg.extra_face_relative_area * max(ref_area, 1e-4)

        sec_candidates: list[RawFaceDetection] = []
        for i, det in enumerate(valid):
            if i == primary_idx:
                continue
            if det.confidence < self._cfg.extra_face_min_confidence:
                continue
            if det.box.h < self._cfg.extra_face_min_height:
                continue
            if primary_snap is not None and det.box.area < min_extra_area:
                continue
            if primary_snap is not None and box_iou(det.box, primary_snap.box) > 0.55:
                continue
            sec_candidates.append(det)

        matched_ids: set[int] = set()
        for det in sec_candidates:
            tid = self._match_secondary(det, matched_ids)
            if tid is not None:
                matched_ids.add(tid)
                t = self._secondary_tracks[tid]
                t.box = self._ema_box(t.box, det.box)
                t.confidence = det.confidence
                t.peak_confidence = max(t.peak_confidence, det.confidence)
                t.keypoints = det.keypoints
                t.last_seen_ts = ts_mono
                t.seen_frames += 1
                if not t.enter_emitted and t.seen_frames >= self._enter_confirm_frames:
                    t.enter_emitted = True
                    if self._cal.calibrated or len(self._secondary_tracks) >= 2:
                        self._unique_visitors += 1
                    events.append(FaceEntryExitEvent(tid, FaceEventKind.ENTER, False, ts_mono, 0.0, t.confidence))
            else:
                new_id = self._next_track_id
                self._next_track_id += 1
                matched_ids.add(new_id)
                t = _ActiveTrack(
                    track_id=new_id,
                    box=det.box,
                    confidence=det.confidence,
                    peak_confidence=det.confidence,
                    keypoints=det.keypoints,
                    entered_ts=ts_mono,
                    last_seen_ts=ts_mono,
                    seen_frames=1,
                    is_primary=False,
                    enter_emitted=(self._enter_confirm_frames == 1),
                )
                self._secondary_tracks[new_id] = t
                if t.enter_emitted:
                    if self._cal.calibrated or len(self._secondary_tracks) >= 2:
                        self._unique_visitors += 1
                    events.append(FaceEntryExitEvent(new_id, FaceEventKind.ENTER, False, ts_mono, 0.0, t.confidence))

        # Expire stale secondary tracks cleanly after grace window
        for tid in list(self._secondary_tracks):
            t = self._secondary_tracks[tid]
            if (ts_mono - t.last_seen_ts) >= self._secondary_exit_grace_s:
                if t.enter_emitted:
                    events.append(
                        FaceEntryExitEvent(
                            tid,
                            FaceEventKind.EXIT,
                            False,
                            ts_mono,
                            max(0.0, t.last_seen_ts - t.entered_ts),
                            t.peak_confidence,
                        )
                    )
                del self._secondary_tracks[tid]

        # Build currently visible secondary snapshots
        sec_snaps = tuple(
            PersistentFaceSnapshot(
                track_id=t.track_id,
                box=t.box,
                confidence=t.confidence,
                keypoints=t.keypoints,
                is_primary=False,
                visible_duration_s=round(max(0.0, ts_mono - t.entered_ts), 2),
                seen_frames=t.seen_frames,
            )
            for t in self._secondary_tracks.values()
            if t.last_seen_ts == ts_mono
        )

        # Debounce additional-face flag (uncalibrated requires >=2 visible!)
        raw_extra = len(sec_snaps) if self._cal.calibrated else (len(sec_snaps) - 1 if len(sec_snaps) >= 2 else 0)
        if raw_extra > 0:
            self._extra_confirm_streak += 1
            self._extra_clear_streak = 0
            if self._extra_confirm_streak >= self._cfg.extra_face_confirm_frames:
                self._extra_confirmed = True
        else:
            self._extra_clear_streak += 1
            self._extra_confirm_streak = 0
            if self._extra_clear_streak >= self._cfg.extra_face_clear_frames:
                self._extra_confirmed = False

        # Sanity clamp math import usage
        _ = math.isfinite(loss_dur)
        return TrackingResultV2(
            ts_mono=ts_mono,
            state=state,
            calibrated=self._cal.calibrated,
            primary_present=primary_snap is not None,
            primary_track=primary_snap,
            secondary_tracks=sec_snaps,
            all_visible_count=len(valid),
            additional_face_confirmed=self._extra_confirmed,
            absence_confirmed=absence_confirmed,
            loss_duration_s=round(loss_dur, 2),
            total_unique_secondary_visitors=self._unique_visitors,
            events=tuple(events),
        )
