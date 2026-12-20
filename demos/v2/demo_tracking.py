"""AirSign 2.0 Demo 2 — Persistent Multi-Face Tracking & Potential Observer View.

Demonstrates FaceTrackerV2 (persistent IDs, ENTER/EXIT events, unique visitor
count) and coarse observer orientation estimation. Note: orientation never
proves that another person can read the screen.

Controls: q / ESC to quit, r to reset tracker state.
"""

from __future__ import annotations

import time
from collections import deque

import cv2

from airsign.core.config import VisionConfig
from airsign.core.enums import ObserverViewingLikelihood
from airsign.core.logging_setup import configure_logging
from airsign.tracking.face_tracker_v2 import FaceTrackerV2
from airsign.tracking.shoulder_surf import estimate_observer_orientation
from airsign.vision.engine import VisionEngine


def _likelihood_color(level: ObserverViewingLikelihood) -> tuple[int, int, int]:
    if level == ObserverViewingLikelihood.ELEVATED:
        return (108, 93, 255)   # red-ish BGR
    if level == ObserverViewingLikelihood.MODERATE:
        return (89, 189, 243)   # amber BGR
    return (154, 217, 54)       # green BGR


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    tracker = FaceTrackerV2(cfg.face, cfg.calibration)
    recent_events: deque[str] = deque(maxlen=4)
    last_seq = -1

    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=True,
        enable_landmarker=False,
        enable_hands=False,
    ) as engine:
        print("AirSign 2.0 Persistent Tracking Demo. Press 'r' to reset, 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = pkt.frame.copy()
                h, w = view.shape[:2]
                analysis = engine.get_latest_analysis()
                if analysis is not None and analysis.observation.seq != last_seq:
                    last_seq = analysis.observation.seq
                    res = tracker.update(analysis.observation.faces, analysis.observation.ts_mono)
                    for ev in res.events:
                        role = "PRIMARY" if ev.is_primary else "VISITOR"
                        line = f"[{ev.kind.value}] ID#{ev.track_id} ({role}) dur={ev.duration_s:.1f}s"
                        print(line)
                        recent_events.append(line)

                    # Draw primary track if calibrated & visible
                    if res.primary_track is not None:
                        p = res.primary_track
                        x1, y1, x2, y2 = int(p.box.x1 * w), int(p.box.y1 * h), int(p.box.x2 * w), int(p.box.y2 * h)
                        cv2.rectangle(view, (x1, y1), (x2, y2), (154, 217, 54), 2)
                        cv2.putText(view, f"PRIMARY #{p.track_id} ({p.visible_duration_s:.1f}s)", (x1, max(18, y1 - 6)),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (154, 217, 54), 1, cv2.LINE_AA)

                    # Draw secondary persistent tracks + coarse viewing estimate
                    for sec in res.secondary_tracks:
                        obs = estimate_observer_orientation(sec, res.primary_track)
                        color = _likelihood_color(obs.likelihood)
                        x1, y1, x2, y2 = int(sec.box.x1 * w), int(sec.box.y1 * h), int(sec.box.x2 * w), int(sec.box.y2 * h)
                        cv2.rectangle(view, (x1, y1), (x2, y2), color, 2)
                        cv2.putText(
                            view,
                            f"ID#{sec.track_id} {obs.approx_viewing_direction} [{obs.likelihood.value} {obs.score:.2f}]",
                            (x1, max(18, y1 - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.44,
                            color,
                            1,
                            cv2.LINE_AA,
                        )

                    cv2.rectangle(view, (8, 8), (w - 8, 66), (18, 12, 8), -1)
                    cv2.putText(
                        view,
                        f"State: {res.state.value} | ExtraConfirmed: {res.additional_face_confirmed} | Unique Visitors: {res.total_unique_secondary_visitors}",
                        (16, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.46,
                        (255, 200, 85),
                        1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        view,
                        "Coarse orientation estimate only — does not prove screen reading",
                        (16, 52),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.42,
                        (170, 185, 205),
                        1,
                        cv2.LINE_AA,
                    )
                    for idx, ev_text in enumerate(reversed(recent_events)):
                        cv2.putText(view, ev_text, (16, h - 14 - idx * 18), cv2.FONT_HERSHEY_SIMPLEX, 0.43,
                                    (210, 225, 240), 1, cv2.LINE_AA)
                cv2.imshow("AirSign 2.0 — Tracking & Potential Observer", view)
            else:
                time.sleep(0.02)
            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("r"):
                tracker.reset()
                recent_events.clear()
                print("Tracker reset.")
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
