"""Phase 2 Demo 4 — Head Pose, Eye Openness (EAR) & Gaze Classification.

Controls:
  c        Calibrate neutral head pose & eye baseline
  q / ESC  Quit cleanly
"""

from __future__ import annotations

import time

import cv2

from airsign.core.config import VisionConfig
from airsign.core.logging_setup import configure_logging
from airsign.vision.engine import VisionEngine
from airsign.vision.overlay_draw import draw_analysis_overlay


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=True,
        enable_landmarker=True,
        enable_hands=False,
    ) as engine:
        print("Gaze & Head Pose demo. Press 'c' to calibrate baseline, 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = draw_analysis_overlay(
                    pkt.frame,
                    engine.get_latest_analysis(),
                    show_faces=True,
                    show_gaze=True,
                    show_hands=False,
                    cal_progress=engine.get_calibration_progress(),
                    title="Gaze & Head Pose",
                )
                cv2.imshow("AirSign — Gaze & Head Pose Demo", view)
            else:
                time.sleep(0.02)
            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                engine.start_calibration()
                print("Calibration started — look naturally at the screen center.")
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
