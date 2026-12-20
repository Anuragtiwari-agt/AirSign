"""Phase 2 Demo 2 — Multi-Face Detection (MediaPipe FaceDetector CPU).

Controls: q / ESC to quit.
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
        enable_landmarker=False,
        enable_hands=False,
    ) as engine:
        print("Face detection demo running (CPU). Press 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                analysis = engine.get_latest_analysis()
                view = draw_analysis_overlay(
                    pkt.frame,
                    analysis,
                    show_faces=True,
                    show_gaze=False,
                    show_hands=False,
                    title="Face Detection",
                )
                cv2.imshow("AirSign — Face Detection Demo", view)
            else:
                time.sleep(0.02)
            if (cv2.waitKey(15) & 0xFF) in (ord("q"), 27):
                break
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
