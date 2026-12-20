"""Phase 2 Demo 5 — Open-Palm Hand Gesture Instant Privacy Trigger.

Controls:
  1 / 2 / 3  Switch sensitivity (Low / Medium / High)
  q / ESC    Quit cleanly
"""

from __future__ import annotations

import time

import cv2

from airsign.core.config import VisionConfig
from airsign.core.enums import GestureSensitivity
from airsign.core.logging_setup import configure_logging
from airsign.vision.engine import VisionEngine
from airsign.vision.overlay_draw import draw_analysis_overlay


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    trigger_count = 0
    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=False,
        enable_landmarker=False,
        enable_hands=True,
    ) as engine:
        print("Gesture demo running. Hold an upright OPEN PALM to trigger. Keys: 1=Low, 2=Med, 3=High, q=Quit.")
        while True:
            pkt = engine.get_preview_frame()
            analysis = engine.get_latest_analysis()
            if analysis is not None and analysis.gesture_signal.instant_privacy_trigger:
                trigger_count += 1
                print(f"[TRIGGER #{trigger_count}] Open palm privacy activation (conf={analysis.gesture_signal.confidence:.2f})")
            if pkt is not None:
                view = draw_analysis_overlay(
                    pkt.frame,
                    analysis,
                    show_faces=False,
                    show_gaze=False,
                    show_hands=True,
                    title=f"Gesture ({cfg.gesture.sensitivity.value})",
                )
                cv2.imshow("AirSign — Hand Gesture Demo", view)
            else:
                time.sleep(0.02)
            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("1"):
                cfg = cfg.with_gesture_sensitivity(GestureSensitivity.LOW)
                engine.update_config(cfg)
            elif key == ord("2"):
                cfg = cfg.with_gesture_sensitivity(GestureSensitivity.MEDIUM)
                engine.update_config(cfg)
            elif key == ord("3"):
                cfg = cfg.with_gesture_sensitivity(GestureSensitivity.HIGH)
                engine.update_config(cfg)
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
