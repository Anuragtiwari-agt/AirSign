"""AirSign 2.0 Demo 4 — 5-Gesture Landmark Recognizer.

Recognizes: OPEN_PALM, TWO_FINGERS, THUMBS_UP, CLOSED_FIST, HAND_WAVE
with live dwell progress bar, wave reversal meter, and per-gesture cooldown.

Controls: q / ESC to quit.
"""

from __future__ import annotations

import time

import cv2

from airsign.analysis.gesture_recognizer_v2 import GestureConfigV2, GestureRecognizerV2
from airsign.core.config import VisionConfig
from airsign.core.enums import GestureType
from airsign.core.logging_setup import configure_logging
from airsign.vision.engine import VisionEngine

_HAND_LINKS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
)


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    recognizer = GestureRecognizerV2(GestureConfigV2())
    last_seq = -1
    last_res = None
    last_trigger_label = "None yet"

    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=False,
        enable_landmarker=False,
        enable_hands=True,
    ) as engine:
        print("AirSign 2.0 5-Gesture Demo: OPEN_PALM | TWO_FINGERS | THUMBS_UP | CLOSED_FIST | HAND_WAVE")
        print("Press 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = pkt.frame.copy()
                h, w = view.shape[:2]
                analysis = engine.get_latest_analysis()
                if analysis is not None:
                    obs = analysis.observation
                    for hand in obs.hands:
                        pts = [(int(p.x * w), int(p.y * h)) for p in hand.landmarks]
                        for a, b in _HAND_LINKS:
                            cv2.line(view, pts[a], pts[b], (255, 200, 85), 1, cv2.LINE_AA)
                        for pt in pts:
                            cv2.circle(view, pt, 3, (154, 217, 54), -1)

                    if obs.seq != last_seq:
                        last_seq = obs.seq
                        last_res = recognizer.update(obs.hands, obs.ts_mono)
                        if last_res.triggered:
                            last_trigger_label = f"{last_res.gesture.value} (conf={last_res.confidence:.2f})"
                            print(f"[TRIGGER] {last_trigger_label}")

                cv2.rectangle(view, (8, 8), (w - 8, 122), (18, 12, 8), -1)
                if last_res is not None:
                    g_col = (154, 217, 54) if last_res.gesture != GestureType.NONE else (180, 195, 215)
                    cv2.putText(
                        view,
                        f"Gesture: {last_res.gesture.value} | Conf: {last_res.confidence:.2f} | WaveRev: {last_res.wave_reversals}",
                        (16, 32),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.50,
                        g_col,
                        1,
                        cv2.LINE_AA,
                    )
                    # Live dwell bar
                    bar_w = max(120, w - 36)
                    cv2.rectangle(view, (16, 46), (16 + bar_w, 60), (45, 55, 70), -1)
                    fill_w = int(bar_w * last_res.dwell_progress)
                    cv2.rectangle(view, (16, 46), (16 + fill_w, 60), (255, 200, 85), -1)
                    cv2.putText(
                        view,
                        f"Last Trigger: {last_trigger_label} | CD: {last_res.cooldown_remaining_s:.1f}s",
                        (16, 84),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        (225, 232, 240),
                        1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        view,
                        f"Reason: {last_res.reason}",
                        (16, 108),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.42,
                        (170, 185, 205),
                        1,
                        cv2.LINE_AA,
                    )
                cv2.imshow("AirSign 2.0 — 5-Gesture Demo", view)
            else:
                time.sleep(0.02)
            if (cv2.waitKey(15) & 0xFF) in (ord("q"), 27):
                break
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
