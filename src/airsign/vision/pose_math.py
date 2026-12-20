"""Head-pose Euler decomposition, solvePnP fallback, EAR eye openness, and iris ratio math."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import cv2
import numpy as np

from airsign.core.events import EyeMetrics, HeadPose, NormalizedBox

# MediaPipe 478-landmark FaceLandmarker indices
LEFT_EYE_EAR_IDX = (33, 160, 158, 133, 153, 144)    # outer, up1, up2, inner, lo1, lo2
RIGHT_EYE_EAR_IDX = (362, 385, 387, 263, 373, 380)  # inner, up1, up2, outer, lo1, lo2

LEFT_EYE_OUTER, LEFT_EYE_INNER = 33, 133
LEFT_EYE_TOP, LEFT_EYE_BOTTOM = 159, 145
LEFT_IRIS_CENTER = 468

RIGHT_EYE_INNER, RIGHT_EYE_OUTER = 362, 263
RIGHT_EYE_TOP, RIGHT_EYE_BOTTOM = 386, 374
RIGHT_IRIS_CENTER = 473

# Canonical 3D face model points (mm) for solvePnP fallback
_PNP_LANDMARK_IDS = (1, 152, 33, 263, 61, 291)  # nose, chin, l_eye, r_eye, l_mouth, r_mouth
_PNP_MODEL_POINTS = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip
        (0.0, -63.6, -12.5),      # Chin
        (-43.3, 32.7, -26.0),     # Left eye outer corner
        (43.3, 32.7, -26.0),      # Right eye outer corner
        (-28.9, -28.9, -24.1),    # Left mouth corner
        (28.9, -28.9, -24.1),     # Right mouth corner
    ],
    dtype=np.float64,
)


def _dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def rotation_matrix_to_euler_deg(rot: np.ndarray) -> tuple[float, float, float]:
    """Convert a 3x3 OpenGL-convention rotation matrix to (yaw, pitch, roll) degrees.

    Uses gimbal-safe atan2 decomposition:
      yaw   -> rotation around Y (+ = looking right)
      pitch -> rotation around X (+ = looking up)
      roll  -> rotation around Z (+ = tilted clockwise)
    """
    r = np.asarray(rot, dtype=np.float64).reshape(3, 3)
    sy = math.sqrt(r[0, 0] * r[0, 0] + r[1, 0] * r[1, 0])
    singular = sy < 1e-6

    if not singular:
        pitch = math.atan2(r[2, 1], r[2, 2])
        yaw = math.atan2(-r[2, 0], sy)
        roll = math.atan2(r[1, 0], r[0, 0])
    else:
        pitch = math.atan2(-r[1, 2], r[1, 1])
        yaw = math.atan2(-r[2, 0], sy)
        roll = 0.0

    return (
        math.degrees(yaw),
        math.degrees(pitch),
        math.degrees(roll),
    )


def head_pose_from_matrix(
    matrix_4x4: Any,
    nose_tip: tuple[float, float] | None = None,
) -> HeadPose:
    """Extract HeadPose from MediaPipe 4x4 facial_transformation_matrix."""
    mat = np.asarray(matrix_4x4, dtype=np.float64).reshape(4, 4)
    rot = mat[:3, :3]
    yaw, pitch, roll = rotation_matrix_to_euler_deg(rot)
    # MediaPipe matrix aligns +X toward subject's left (camera right), +Y up, +Z out of face.
    # Normalize cleanly to intuitive screen-space directions when frame is mirrored for preview.
    rot_tuple = tuple(float(v) for v in rot.reshape(9))
    return HeadPose(
        yaw_deg=round(yaw, 2),
        pitch_deg=round(pitch, 2),
        roll_deg=round(roll, 2),
        source="matrix",
        nose_tip=nose_tip,
        rotation_matrix=rot_tuple,
    )


def head_pose_from_pnp(
    landmarks: Sequence[Any],
    frame_w: int,
    frame_h: int,
) -> HeadPose | None:
    """Fallback head-pose estimator via cv2.solvePnP when matrix output is unavailable."""
    if len(landmarks) < 300 or frame_w <= 0 or frame_h <= 0:
        return None
    image_points = np.array(
        [(landmarks[i].x * frame_w, landmarks[i].y * frame_h) for i in _PNP_LANDMARK_IDS],
        dtype=np.float64,
    )
    focal = float(frame_w)
    cam_matrix = np.array(
        [
            [focal, 0.0, frame_w / 2.0],
            [0.0, focal, frame_h / 2.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)
    ok, rvec, _tvec = cv2.solvePnP(
        _PNP_MODEL_POINTS,
        image_points,
        cam_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not ok:
        return None
    rot, _ = cv2.Rodrigues(rvec)
    # Align OpenCV camera axes (+Y down, +Z forward) with OpenGL (+Y up, -Z forward)
    flip = np.diag([1.0, -1.0, -1.0])
    rot_gl = flip @ rot
    yaw, pitch, roll = rotation_matrix_to_euler_deg(rot_gl)
    nose = (float(landmarks[1].x), float(landmarks[1].y))
    return HeadPose(
        yaw_deg=round(yaw, 2),
        pitch_deg=round(pitch, 2),
        roll_deg=round(roll, 2),
        source="pnp",
        nose_tip=nose,
        rotation_matrix=tuple(float(v) for v in rot_gl.reshape(9)),
    )


def compute_ear(points: Sequence[tuple[float, float]]) -> float | None:
    """Compute Eye Aspect Ratio (EAR) from 6 ordered contour points."""
    if len(points) != 6:
        return None
    horiz = _dist2(points[0], points[3])
    if horiz < 1e-6:
        return None
    vert1 = _dist2(points[1], points[5])
    vert2 = _dist2(points[2], points[4])
    return (vert1 + vert2) / (2.0 * horiz)


def _ratio_along_axis(
    target: tuple[float, float],
    p_min: tuple[float, float],
    p_max: tuple[float, float],
) -> float | None:
    span = _dist2(p_min, p_max)
    if span < 1e-6:
        return None
    vx, vy = p_max[0] - p_min[0], p_max[1] - p_min[1]
    proj = ((target[0] - p_min[0]) * vx + (target[1] - p_min[1]) * vy) / (span * span)
    return max(0.0, min(1.0, proj))


def extract_eye_metrics(landmarks: Sequence[Any]) -> EyeMetrics:
    """Extract EAR openness, eye contour points, and normalized iris H/V ratios."""
    n = len(landmarks)
    if n < 390:
        return EyeMetrics()

    def xy(idx: int) -> tuple[float, float]:
        lm = landmarks[idx]
        return (float(lm.x), float(lm.y))

    left_pts = tuple(xy(i) for i in LEFT_EYE_EAR_IDX)
    right_pts = tuple(xy(i) for i in RIGHT_EYE_EAR_IDX)
    left_ear = compute_ear(left_pts)
    right_ear = compute_ear(right_pts)
    ears = [e for e in (left_ear, right_ear) if e is not None]
    mean_ear = sum(ears) / len(ears) if ears else None

    l_iris_h: float | None = None
    r_iris_h: float | None = None
    l_iris_v: float | None = None
    r_iris_v: float | None = None
    l_center: tuple[float, float] | None = None
    r_center: tuple[float, float] | None = None

    if n >= 478:
        l_center = xy(LEFT_IRIS_CENTER)
        r_center = xy(RIGHT_IRIS_CENTER)

        # Ensure p_min -> p_max runs left-to-right in image x so ratio increases toward right
        l_c1, l_c2 = xy(LEFT_EYE_OUTER), xy(LEFT_EYE_INNER)
        if l_c1[0] > l_c2[0]:
            l_c1, l_c2 = l_c2, l_c1
        l_iris_h = _ratio_along_axis(l_center, l_c1, l_c2)

        r_c1, r_c2 = xy(RIGHT_EYE_INNER), xy(RIGHT_EYE_OUTER)
        if r_c1[0] > r_c2[0]:
            r_c1, r_c2 = r_c2, r_c1
        r_iris_h = _ratio_along_axis(r_center, r_c1, r_c2)

        # Ensure vertical runs top-to-bottom in image y
        l_t, l_b = xy(LEFT_EYE_TOP), xy(LEFT_EYE_BOTTOM)
        if l_t[1] > l_b[1]:
            l_t, l_b = l_b, l_t
        l_iris_v = _ratio_along_axis(l_center, l_t, l_b)

        r_t, r_b = xy(RIGHT_EYE_TOP), xy(RIGHT_EYE_BOTTOM)
        if r_t[1] > r_b[1]:
            r_t, r_b = r_b, r_t
        r_iris_v = _ratio_along_axis(r_center, r_t, r_b)

    h_vals = [v for v in (l_iris_h, r_iris_h) if v is not None]
    v_vals = [v for v in (l_iris_v, r_iris_v) if v is not None]

    return EyeMetrics(
        left_ear=round(left_ear, 4) if left_ear is not None else None,
        right_ear=round(right_ear, 4) if right_ear is not None else None,
        mean_ear=round(mean_ear, 4) if mean_ear is not None else None,
        left_iris_h_ratio=round(l_iris_h, 4) if l_iris_h is not None else None,
        right_iris_h_ratio=round(r_iris_h, 4) if r_iris_h is not None else None,
        left_iris_v_ratio=round(l_iris_v, 4) if l_iris_v is not None else None,
        right_iris_v_ratio=round(r_iris_v, 4) if r_iris_v is not None else None,
        mean_iris_h_ratio=round(sum(h_vals) / len(h_vals), 4) if h_vals else None,
        mean_iris_v_ratio=round(sum(v_vals) / len(v_vals), 4) if v_vals else None,
        left_eye_landmarks=left_pts,
        right_eye_landmarks=right_pts,
        left_iris_center=l_center,
        right_iris_center=r_center,
    )


def bbox_from_landmarks(landmarks: Sequence[Any]) -> NormalizedBox | None:
    if not landmarks:
        return None
    xs = [float(lm.x) for lm in landmarks]
    ys = [float(lm.y) for lm in landmarks]
    x1, x2 = max(0.0, min(xs)), min(1.0, max(xs))
    y1, y2 = max(0.0, min(ys)), min(1.0, max(ys))
    w, h = x2 - x1, y2 - y1
    if w <= 0.0 or h <= 0.0:
        return None
    return NormalizedBox(cx=(x1 + x2) / 2.0, cy=(y1 + y2) / 2.0, w=w, h=h)
