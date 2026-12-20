"""Shared OpenCV annotation renderer for Phase 2 computer vision demos."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from airsign.core.enums import CalibrationStatus, GazeDirection, GestureType
from airsign.core.events import CalibrationProgress, NormalizedBox, VisionFrameAnalysis

# Colors (BGR) aligned with AirSign dark glassmorphism palette
CYAN = (238, 211, 34)       # #22D3EE
GREEN = (129, 185, 16)      # #10B981
AMBER = (11, 158, 245)      # #F59E0B
RED = (68, 68, 239)         # #EF4444
SLATE = (184, 163, 148)     # #94A3B8
NAVY = (22, 11, 7)          # #070B16
WHITE = (249, 245, 241)     # #F1F5F9

HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)


def _draw_box(
    img: Any,
    box: NormalizedBox,
    color: tuple[int, int, int],
    label: str,
    thickness: int = 2,
) -> None:
    h, w = img.shape[:2]
    x1, y1 = int(box.x1 * w), int(box.y1 * h)
    x2, y2 = int(box.x2 * w), int(box.y2 * h)
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
    cv2.putText(
        img,
        label,
        (x1, max(18, y1 - 8)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        color,
        1,
        cv2.LINE_AA,
    )


def _draw_head_axes(img: Any, analysis: VisionFrameAnalysis) -> None:
    pose = analysis.observation.head_pose
    if pose is None or pose.nose_tip is None or pose.rotation_matrix is None:
        return
    h, w = img.shape[:2]
    nx = int(pose.nose_tip[0] * w)
    ny = int(pose.nose_tip[1] * h)
    rot = np.asarray(pose.rotation_matrix, dtype=np.float64).reshape(3, 3)
    axis_len = 56.0
    axes = [
        (np.array([axis_len, 0.0, 0.0]), (80, 80, 255)),   # X (red)
        (np.array([0.0, -axis_len, 0.0]), (80, 230, 110)), # Y up in screen (green)
        (np.array([0.0, 0.0, -axis_len]), CYAN),           # Z forward (cyan)
    ]
    for vec, col in axes:
        proj = rot @ vec
        end = (int(nx + proj[0]), int(ny - proj[1]))
        cv2.arrowedLine(img, (nx, ny), end, col, 2, cv2.LINE_AA, tipLength=0.22)


def draw_analysis_overlay(
    frame_bgr: Any,
    analysis: VisionFrameAnalysis | None,
    *,
    show_faces: bool = True,
    show_gaze: bool = True,
    show_hands: bool = True,
    show_hud: bool = True,
    cal_progress: CalibrationProgress | None = None,
    title: str = "AirSign Vision Demo",
) -> Any:
    """Return an annotated copy of frame_bgr for interactive demos."""
    canvas = frame_bgr.copy()
    h, w = canvas.shape[:2]

    if analysis is not None:
        obs = analysis.observation
        fs = analysis.face_signal
        gs = analysis.gaze_signal
        hs = analysis.gesture_signal

        if show_faces:
            if fs.primary_face is not None:
                _draw_box(
                    canvas,
                    fs.primary_face.box,
                    GREEN,
                    f"PRIMARY ({fs.primary_face.confidence:.2f})",
                    thickness=2,
                )
            for ef in fs.extra_faces:
                col = RED if fs.calibrated else AMBER
                lbl = f"EXTRA ({ef.confidence:.2f})" if fs.calibrated else f"FACE ({ef.confidence:.2f}) [UNCAL]"
                _draw_box(canvas, ef.box, col, lbl, thickness=2)

            if fs.extra_face_confirmed:
                cv2.rectangle(canvas, (0, 0), (w - 1, h - 1), RED, 6)
                cv2.putText(canvas, "SHOULDER SURFER DETECTED", (16, h - 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, RED, 2, cv2.LINE_AA)

        if show_gaze:
            _draw_head_axes(canvas, analysis)
            eyes = obs.eye_metrics
            if eyes is not None:
                for pt in eyes.left_eye_landmarks + eyes.right_eye_landmarks:
                    cv2.circle(canvas, (int(pt[0] * w), int(pt[1] * h)), 2, CYAN, -1, cv2.LINE_AA)
                for center in (eyes.left_iris_center, eyes.right_iris_center):
                    if center is not None:
                        cv2.circle(canvas, (int(center[0] * w), int(center[1] * h)), 3, AMBER, -1, cv2.LINE_AA)

        if show_hands:
            for hand in obs.hands:
                pts = [(int(p.x * w), int(p.y * h)) for p in hand.landmarks]
                for a, b in HAND_CONNECTIONS:
                    if a < len(pts) and b < len(pts):
                        cv2.line(canvas, pts[a], pts[b], CYAN, 2, cv2.LINE_AA)
                for pt in pts:
                    cv2.circle(canvas, pt, 3, WHITE, -1, cv2.LINE_AA)
                if pts and hs.dwell_progress > 0.0:
                    wrist = pts[0]
                    end_ang = int(360 * hs.dwell_progress)
                    ring_col = RED if hs.triggered else AMBER
                    cv2.ellipse(canvas, wrist, (24, 24), -90, 0, end_ang, ring_col, 3, cv2.LINE_AA)

            if hs.instant_privacy_trigger:
                cv2.putText(canvas, "PALM PRIVACY TRIGGER!", (16, h - 52), cv2.FONT_HERSHEY_SIMPLEX, 0.75, RED, 2, cv2.LINE_AA)

        if show_hud:
            cv2.rectangle(canvas, (8, 8), (330, 128), NAVY, -1)
            cv2.rectangle(canvas, (8, 8), (330, 128), CYAN, 1)
            gaze_col = GREEN if gs.direction == GazeDirection.LOOKING_AT_SCREEN else (AMBER if gs.direction == GazeDirection.UNCERTAIN else RED)
            lines = [
                (f"{title} | {obs.effective_fps:.1f} FPS | {obs.inference_ms:.1f}ms", CYAN),
                (f"Track: {fs.state.value} | Extra: {len(fs.extra_faces)} ({'ALERT' if fs.extra_face_confirmed else 'OK'})", WHITE),
                (f"Gaze: {gs.direction.value}", gaze_col),
                (
                    f"Pose Y={gs.yaw_rel_deg or 0:+.1f} P={gs.pitch_rel_deg or 0:+.1f} EAR={gs.eye_openness_ear or 0:.2f}",
                    SLATE,
                ),
                (
                    f"Palm: {hs.gesture.value} dwell={hs.dwell_progress*100:.0f}% | Lum={obs.diagnostics.mean_luminance:.0f} ({obs.diagnostics.quality.value})",
                    SLATE if hs.gesture == GestureType.NONE else AMBER,
                ),
            ]
            y = 26
            for txt, col in lines:
                cv2.putText(canvas, txt, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.43, col, 1, cv2.LINE_AA)
                y += 22

    if cal_progress is not None and cal_progress.status in (
        CalibrationStatus.WAITING_FOR_SINGLE_FACE,
        CalibrationStatus.SAMPLING,
        CalibrationStatus.FAILED,
    ):
        cv2.rectangle(canvas, (8, h - 68), (w - 8, h - 8), NAVY, -1)
        col = RED if cal_progress.status == CalibrationStatus.FAILED else CYAN
        cv2.rectangle(canvas, (8, h - 68), (w - 8, h - 8), col, 1)
        cv2.putText(canvas, cal_progress.message, (16, h - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.46, WHITE, 1, cv2.LINE_AA)
        bar_w = int((w - 32) * cal_progress.progress)
        cv2.rectangle(canvas, (16, h - 26), (w - 16, h - 16), SLATE, 1)
        if bar_w > 0:
            cv2.rectangle(canvas, (16, h - 26), (16 + bar_w, h - 16), GREEN, -1)

    return canvas
