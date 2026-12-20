"""Calibration-driven primary user face tracker & shoulder-surfer detector.

Architecture refinement (Phase 2):
  Unlike naive largest-face heuristics, the primary user MUST be anchored via
  CalibrationProfile. When uncalibrated and require_calibration_for_primary is
  enabled, detected faces are reported cleanly without auto-promoting the
  largest face to primary user.
"""

from __future__ import annotations

import math

from airsign.core.config import FaceDetectionConfig
from airsign.core.enums import PrimaryTrackState
from airsign.core.events import (
    CalibrationProfile,
    FaceTrackingSignal,
    NormalizedBox,
    RawFaceDetection,
    TrackedFace,
)


def box_iou(a: NormalizedBox, b: NormalizedBox) -> float:
    ix1 = max(a.x1, b.x1)
    iy1 = max(a.y1, b.y1)
    ix2 = min(a.x2, b.x2)
    iy2 = min(a.y2, b.y2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    union = a.area + b.area - inter
    return inter / union if union > 0.0 else 0.0


def center_distance(a: NormalizedBox, b: NormalizedBox) -> float:
    return math.hypot(a.cx - b.cx, a.cy - b.cy)


class FaceTracker:
    """Tracks the calibrated primary user and flags additional people with debounce."""

    def __init__(self, config: FaceDetectionConfig, calibration: CalibrationProfile | None = None) -> None:
        self._cfg = config
        self._cal = calibration if calibration is not None else CalibrationProfile()
        self._primary_box: NormalizedBox | None = None
        self._primary_id: int = 1
        self._next_id: int = 2
        self._last_seen_ts: float | None = None
        self._extra_confirm_streak: int = 0
        self._extra_clear_streak: int = 0
        self._extra_confirmed: bool = False
        self._anchor_box: NormalizedBox | None = self._build_anchor_box(self._cal)

    @staticmethod
    def _build_anchor_box(cal: CalibrationProfile) -> NormalizedBox | None:
        if not cal.calibrated:
            return None
        return NormalizedBox(cx=cal.primary_cx, cy=cal.primary_cy, w=cal.primary_w, h=cal.primary_h)

    def update_config(self, config: FaceDetectionConfig) -> None:
        self._cfg = config

    def apply_calibration(self, calibration: CalibrationProfile) -> None:
        self._cal = calibration
        self._anchor_box = self._build_anchor_box(calibration)
        self._primary_box = self._anchor_box
        self._last_seen_ts = None
        self._extra_confirm_streak = 0
        self._extra_clear_streak = 0
        self._extra_confirmed = False

    def reset_track(self) -> None:
        """Reset transient tracking state back to the calibrated anchor."""
        self._primary_box = self._anchor_box
        self._last_seen_ts = None
        self._extra_confirm_streak = 0
        self._extra_clear_streak = 0
        self._extra_confirmed = False

    def _match_score(self, det: RawFaceDetection, ref: NormalizedBox) -> float:
        dist = center_distance(det.box, ref)
        if dist > self._cfg.max_center_distance:
            return 0.0
        ref_area = max(ref.area, 1e-6)
        area_ratio = det.box.area / ref_area
        if area_ratio < self._cfg.scale_ratio_min or area_ratio > self._cfg.scale_ratio_max:
            return 0.0

        iou = box_iou(det.box, ref)
        dist_score = max(0.0, 1.0 - dist / max(self._cfg.max_center_distance, 1e-6))
        scale_sim = min(area_ratio, 1.0 / area_ratio)
        return (
            0.45 * iou
            + 0.25 * dist_score
            + 0.20 * scale_sim
            + 0.10 * det.confidence
        )

    def _ema_box(self, prev: NormalizedBox, curr: NormalizedBox) -> NormalizedBox:
        a = self._cfg.track_ema_alpha
        return NormalizedBox(
            cx=a * curr.cx + (1.0 - a) * prev.cx,
            cy=a * curr.cy + (1.0 - a) * prev.cy,
            w=a * curr.w + (1.0 - a) * prev.w,
            h=a * curr.h + (1.0 - a) * prev.h,
        )

    def update(self, detections: tuple[RawFaceDetection, ...], ts_mono: float) -> FaceTrackingSignal:
        valid = [d for d in detections if d.confidence >= self._cfg.min_detection_confidence]

        # If uncalibrated and calibration is required, do NOT assume largest face is primary.
        # However, 0 faces (everyone left!) and 2+ faces (extra viewer!) are unambiguous
        # safety threats and MUST still trigger protection even before calibration completes.
        if self._cfg.require_calibration_for_primary and not self._cal.calibrated:
            extra_tracked = tuple(
                TrackedFace(track_id=100 + i, box=d.box, confidence=d.confidence, is_primary=False)
                for i, d in enumerate(valid)
            )
            if len(valid) == 0:
                if self._last_seen_ts is None:
                    self._last_seen_ts = ts_mono
                loss_duration = max(0.0, ts_mono - self._last_seen_ts)
                absence_confirmed = loss_duration >= self._cfg.absence_grace_s
                state = PrimaryTrackState.LOST if absence_confirmed else PrimaryTrackState.GRACE
            else:
                self._last_seen_ts = ts_mono
                loss_duration = 0.0
                absence_confirmed = False
                state = PrimaryTrackState.UNCALIBRATED

            raw_extra = len(valid) - 1 if len(valid) >= 2 else 0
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

            return FaceTrackingSignal(
                ts_mono=ts_mono,
                state=state,
                calibrated=False,
                primary_present=False,
                primary_face=None,
                extra_faces=extra_tracked,
                extra_face_count_raw=raw_extra,
                extra_face_confirmed=self._extra_confirmed,
                loss_duration_s=loss_duration,
                absence_confirmed=absence_confirmed,
                all_detected_count=len(valid),
            )

        # Pick best reference box: active track if fresh, else calibrated anchor
        ref_box = self._primary_box if self._primary_box is not None else self._anchor_box
        best_idx: int | None = None
        best_score = 0.0

        if ref_box is not None:
            for idx, det in enumerate(valid):
                score = self._match_score(det, ref_box)
                # Slightly blend with calibrated anchor so a drifting bystander cannot hijack the track
                if self._anchor_box is not None and ref_box is not self._anchor_box:
                    anchor_dist = center_distance(det.box, self._anchor_box)
                    anchor_bonus = max(0.0, 1.0 - anchor_dist / 0.55)
                    score = 0.78 * score + 0.22 * anchor_bonus * score
                if score > best_score:
                    best_score = score
                    best_idx = idx
        elif valid:
            # Only reachable if require_calibration_for_primary was explicitly disabled
            best_idx = min(
                range(len(valid)),
                key=lambda i: math.hypot(valid[i].box.cx - 0.5, valid[i].box.cy - 0.5),
            )
            best_score = 1.0

        primary_face: TrackedFace | None = None
        extra_candidates: list[RawFaceDetection] = []

        if best_idx is not None and best_score >= self._cfg.match_score_threshold:
            matched = valid[best_idx]
            if self._primary_box is not None:
                smoothed = self._ema_box(self._primary_box, matched.box)
            else:
                smoothed = matched.box
            self._primary_box = smoothed
            self._last_seen_ts = ts_mono
            primary_face = TrackedFace(
                track_id=self._primary_id,
                box=matched.box,
                confidence=matched.confidence,
                is_primary=True,
            )
            state = PrimaryTrackState.TRACKED
            loss_duration = 0.0
            absence_confirmed = False
            extra_candidates = [d for i, d in enumerate(valid) if i != best_idx]
        else:
            if self._last_seen_ts is None:
                self._last_seen_ts = ts_mono
            loss_duration = max(0.0, ts_mono - self._last_seen_ts)
            if loss_duration >= self._cfg.absence_grace_s:
                state = PrimaryTrackState.LOST
                absence_confirmed = True
                # Reset transient box back to calibrated anchor after confirmed absence
                self._primary_box = self._anchor_box
            else:
                state = PrimaryTrackState.GRACE
                absence_confirmed = False
            extra_candidates = list(valid)

        # Evaluate extra (shoulder-surfer) faces with size & confidence gates
        ref_area = (
            primary_face.box.area
            if primary_face is not None
            else (self._cal.primary_area if self._cal.calibrated else 0.06)
        )
        min_extra_area = self._cfg.extra_face_relative_area * max(ref_area, 1e-4)

        extra_faces: list[TrackedFace] = []
        for idx, cand in enumerate(detections):
            if primary_face is not None and cand.box == primary_face.box and cand.confidence == primary_face.confidence:
                continue
            if cand.confidence < self._cfg.extra_face_min_confidence:
                continue
            if cand.box.h < self._cfg.extra_face_min_height:
                continue
            # Require candidate to be sufficiently large compared to primary face (ignore tiny posters)
            if primary_face is not None and cand.box.area < min_extra_area:
                continue
            # Skip duplicate overlap with primary face box
            if primary_face is not None and box_iou(cand.box, primary_face.box) > 0.55:
                continue
            extra_faces.append(
                TrackedFace(
                    track_id=self._next_id + idx,
                    box=cand.box,
                    confidence=cand.confidence,
                    is_primary=False,
                )
            )

        # Avoid double-counting from raw detections list if valid filtered it
        if not extra_faces and len(extra_candidates) > 0:
            for idx, cand in enumerate(extra_candidates):
                if (
                    cand.confidence >= self._cfg.extra_face_min_confidence
                    and cand.box.h >= self._cfg.extra_face_min_height
                    and (primary_face is None or cand.box.area >= min_extra_area)
                ):
                    extra_faces.append(
                        TrackedFace(
                            track_id=self._next_id + idx,
                            box=cand.box,
                            confidence=cand.confidence,
                            is_primary=False,
                        )
                    )

        # Persistence debounce for extra-face confirmation
        raw_extra_count = len(extra_faces)
        if raw_extra_count > 0:
            self._extra_confirm_streak += 1
            self._extra_clear_streak = 0
            if self._extra_confirm_streak >= self._cfg.extra_face_confirm_frames:
                self._extra_confirmed = True
        else:
            self._extra_clear_streak += 1
            self._extra_confirm_streak = 0
            if self._extra_clear_streak >= self._cfg.extra_face_clear_frames:
                self._extra_confirmed = False

        return FaceTrackingSignal(
            ts_mono=ts_mono,
            state=state,
            calibrated=self._cal.calibrated,
            primary_present=primary_face is not None,
            primary_face=primary_face,
            extra_faces=tuple(extra_faces),
            extra_face_count_raw=raw_extra_count,
            extra_face_confirmed=self._extra_confirmed,
            loss_duration_s=loss_duration,
            absence_confirmed=absence_confirmed,
            all_detected_count=len(valid),
        )
