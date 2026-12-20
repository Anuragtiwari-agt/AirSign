"""Potential shoulder-surfing & secondary-face viewing direction estimator.

Epistemic honesty guarantee:
  Standard RGB webcams CANNOT prove whether another person can read the user's
  monitor. This estimator combines coarse face orientation relative to the camera
  (from BlazeFace 6 keypoints), relative position, and proximity proxy to rank
  *potential* screen-viewing likelihood.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from airsign.core.enums import ObserverViewingLikelihood
from airsign.tracking.face_tracker_v2 import PersistentFaceSnapshot


@dataclass(frozen=True, slots=True)
class ObserverAssessment:
    track_id: int
    approx_yaw_ratio: float | None       # [-1..+1]: 0=facing camera, -1=turned left, +1=turned right
    approx_viewing_direction: str        # TOWARD_CAMERA | TOWARD_PRIMARY | LEFT | RIGHT | UNKNOWN
    rel_dx_from_primary: float
    rel_dy_from_primary: float
    proximity_proxy: float               # relative face height [0..1]
    likelihood: ObserverViewingLikelihood
    score: float                         # [0.0 .. 1.0] potential exposure score
    note: str = "Approximate orientation only — does not prove screen observation"


def estimate_observer_orientation(
    observer: PersistentFaceSnapshot,
    primary: PersistentFaceSnapshot | None = None,
) -> ObserverAssessment:
    """Estimate coarse viewing direction & potential shoulder-surfing likelihood."""
    kps = observer.keypoints
    # BlazeFace 6 keypoints order: [right_eye, left_eye, nose_tip, mouth, right_ear, left_ear]
    yaw_ratio: float | None = None
    view_dir = "UNKNOWN"
    facing_score = 0.45  # neutral fallback when keypoints unavailable

    if len(kps) >= 3:
        eye_a, eye_b, nose = kps[0], kps[1], kps[2]
        eye_mid_x = 0.5 * (eye_a[0] + eye_b[0])
        eye_span = max(abs(eye_b[0] - eye_a[0]), 1e-4)
        # Signed horizontal nose displacement normalized by half inter-ocular span
        raw_ratio = (nose[0] - eye_mid_x) / (0.5 * eye_span)
        yaw_ratio = round(max(-1.5, min(1.5, raw_ratio)), 3)

        if abs(yaw_ratio) <= 0.35:
            view_dir = "TOWARD_CAMERA"
            facing_score = 0.90
        elif primary is not None and (
            (yaw_ratio > 0.35 and primary.box.cx > observer.box.cx)
            or (yaw_ratio < -0.35 and primary.box.cx < observer.box.cx)
        ):
            view_dir = "TOWARD_PRIMARY"
            facing_score = 0.85
        elif yaw_ratio < -0.35:
            view_dir = "LEFT"
            facing_score = 0.30
        else:
            view_dir = "RIGHT"
            facing_score = 0.30

    # Relative position to primary user
    if primary is not None:
        dx = observer.box.cx - primary.box.cx
        dy = observer.box.cy - primary.box.cy
        center_prox = max(0.0, 1.0 - math.hypot(dx, dy) / 0.85)
    else:
        dx = observer.box.cx - 0.5
        dy = observer.box.cy - 0.48
        center_prox = max(0.0, 1.0 - math.hypot(dx, dy) / 0.85)

    # Larger bounding box height = closer to camera/screen (rough proxy)
    prox = max(0.0, min(1.0, observer.box.h / 0.35))

    # Weighted potential exposure score
    score = max(0.0, min(1.0, 0.45 * facing_score + 0.30 * prox + 0.25 * center_prox))
    score *= max(0.5, min(1.0, observer.confidence))

    if view_dir == "UNKNOWN" and observer.confidence < 0.6:
        likelihood = ObserverViewingLikelihood.UNKNOWN
    elif score >= 0.65:
        likelihood = ObserverViewingLikelihood.ELEVATED
    elif score >= 0.40:
        likelihood = ObserverViewingLikelihood.MODERATE
    else:
        likelihood = ObserverViewingLikelihood.LOW

    return ObserverAssessment(
        track_id=observer.track_id,
        approx_yaw_ratio=yaw_ratio,
        approx_viewing_direction=view_dir,
        rel_dx_from_primary=round(dx, 3),
        rel_dy_from_primary=round(dy, 3),
        proximity_proxy=round(prox, 3),
        likelihood=likelihood,
        score=round(score, 3),
    )
