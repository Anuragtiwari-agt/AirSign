"""AirSign 2.0 Demo 3 — Attention, Coarse Gaze, Blink Rate & Eye Closure.

Shows head-pose yaw/pitch/roll, coarse gaze direction, attention score,
rolling blink counter/BPM, sustained eye closure duration, and UNCERTAIN
fallback on poor lighting or frozen feed.

Controls: q / ESC to quit, r to reset blink counter.
"""

from __future__ import annotations

import time

import cv2

from airsign.analysis.attention_analyzer import AttentionAnalyzer
from airsign.core.config import VisionConfig
from airsign.core.enums import GazeDirection
from airsign.core.logging_setup import configure_logging
from airsign.vision.engine import VisionEngine
from airsign.vision.frame_quality import EnvironmentMonitor


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    env_mon = EnvironmentMonitor(cfg.camera)
    analyzer = AttentionAnalyzer(cfg.gaze, cfg.calibration)
    last_seq = -1
    last_res = None

    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=True,
        enable_landmarker=True,
        enable_hands=False,
    ) as engine:
        print("AirSign 2.0 Attention & Gaze Demo. Press 'r' to reset blinks, 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = pkt.frame.copy()
                h, w = view.shape[:2]
                health = env_mon.update(view, pkt.ts_mono)
                analysis = engine.get_latest_analysis()
                if analysis is not None and analysis.observation.seq != last_seq:
                    obs = analysis.observation
                    last_seq = obs.seq
                    face_present = len(obs.faces) > 0 or obs.face_landmarks_present
                    last_res = analyzer.update(
                        ts_mono=obs.ts_mono,
                        primary_face_present=face_present,
                        head_pose=obs.head_pose,
                        eye_metrics=obs.eye_metrics,
                        frame_quality=health.diagnostics.quality,
                    )

                cv2.rectangle(view, (8, 8), (w - 8, 128), (18, 12, 8), -1)
                if last_res is not None:
                    g = last_res.gaze
                    d_col = (
                        (154, 217, 54)
                        if g.direction == GazeDirection.LOOKING_AT_SCREEN
                        else (89, 189, 243)
                        if g.direction == GazeDirection.UNCERTAIN
                        else (108, 93, 255)
                    )
                    cv2.putText(
                        view,
                        f"Gaze: {g.direction.value} | Attention: {last_res.attention_score:.2f}",
                        (16, 32),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        d_col,
                        1,
                        cv2.LINE_AA,
                    )
                    yaw_s = f"{g.yaw_rel_deg:+.1f}" if g.yaw_rel_deg is not None else "--"
                    pitch_s = f"{g.pitch_rel_deg:+.1f}" if g.pitch_rel_deg is not None else "--"
                    ear_s = f"{g.eye_openness_ear:.3f}" if g.eye_openness_ear is not None else "--"
                    cv2.putText(
                        view,
                        f"Yaw: {yaw_s} deg | Pitch: {pitch_s} deg | EAR: {ear_s}",
                        (16, 58),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.48,
                        (225, 232, 240),
                        1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        view,
                        f"Blinks: {last_res.blink_count} ({last_res.blinks_per_min:.1f}/min) | Closed: {last_res.eyes_closed} ({last_res.eye_closure_duration_s:.1f}s)",
                        (16, 84),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.46,
                        (255, 200, 85),
                        1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        view,
                        last_res.note[:72],
                        (16, 110),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.40,
                        (170, 185, 205),
                        1,
                        cv2.LINE_AA,
                    )
                else:
                    cv2.putText(view, "Waiting for face landmarks...", (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (200, 210, 225), 1)
                cv2.imshow("AirSign 2.0 — Attention & Blink Demo", view)
            else:
                time.sleep(0.02)
            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("r"):
                analyzer.reset()
                print("Attention & blink counters reset.")
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
