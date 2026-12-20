"""AirSign 2.0 Demo 5 — Calibration & Recalibration Workflow.

Establishes primary user anchor, neutral head pose, eye/iris baseline, camera
alignment score, and lighting/contrast baseline. Numeric geometry only (zero
images/frames are ever saved).

Controls:
  c — start calibration
  r — recalibrate
  s — save numeric baseline JSON to demos/v2/calibration_baseline.json
  q / ESC — quit
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2

from airsign.core.config import VisionConfig
from airsign.core.enums import CalibrationStatus
from airsign.core.logging_setup import configure_logging
from airsign.tracking.calibration_v2 import CalibrationWorkflowV2
from airsign.vision.engine import VisionEngine


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    cal_wf = CalibrationWorkflowV2(cfg.calibration_cfg)
    save_path = Path(__file__).resolve().parent / "calibration_baseline.json"
    last_seq = -1
    last_prog = None

    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=True,
        enable_landmarker=True,
        enable_hands=False,
    ) as engine:
        print("AirSign 2.0 Calibration Demo. Press 'c' start, 'r' recalibrate, 's' save JSON, 'q' quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = pkt.frame.copy()
                h, w = view.shape[:2]
                analysis = engine.get_latest_analysis()
                if analysis is not None and analysis.observation.seq != last_seq:
                    last_seq = analysis.observation.seq
                    if cal_wf.status in (CalibrationStatus.WAITING_FOR_SINGLE_FACE, CalibrationStatus.SAMPLING):
                        last_prog = cal_wf.feed(analysis.observation, int(time.time() * 1000))
                        if last_prog.status == CalibrationStatus.COMPLETED and cal_wf.last_baseline is not None:
                            b = cal_wf.last_baseline
                            print(
                                f"[CALIBRATED] yaw={b.profile.base_yaw_deg:+.1f} pitch={b.profile.base_pitch_deg:+.1f} "
                                f"align={b.alignment_score:.2f} light={b.profile.lighting_condition.value}"
                            )

                # Center alignment guide
                cv2.circle(view, (w // 2, int(h * 0.48)), 6, (255, 200, 85), 1, cv2.LINE_AA)
                cv2.rectangle(view, (8, 8), (w - 8, 126), (18, 12, 8), -1)
                status = last_prog.status.value if last_prog is not None else cal_wf.status.value
                pct = int((last_prog.progress if last_prog is not None else 0.0) * 100)
                cv2.putText(view, f"Calibration: {status} ({pct}%)", (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (255, 200, 85), 1, cv2.LINE_AA)
                msg = last_prog.message if last_prog is not None else "Press 'c' to calibrate with only your face visible."
                cv2.putText(view, msg[:68], (16, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (225, 232, 240), 1, cv2.LINE_AA)

                if cal_wf.last_baseline is not None:
                    b = cal_wf.last_baseline
                    cv2.putText(
                        view,
                        f"Pose({b.profile.base_yaw_deg:+.1f},{b.profile.base_pitch_deg:+.1f}) Align:{b.alignment_score:.2f} Lum:{b.profile.mean_luminance:.0f} Contrast:{b.contrast_baseline:.0f}",
                        (16, 84),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.43,
                        (154, 217, 54),
                        1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(view, f"Hint: {b.profile.camera_alignment_hint} | 's' saves JSON", (16, 108),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (180, 195, 215), 1, cv2.LINE_AA)
                else:
                    cv2.rectangle(view, (16, 76), (w - 16, 90), (45, 55, 70), -1)
                    fill = int((w - 32) * (last_prog.progress if last_prog is not None else 0.0))
                    cv2.rectangle(view, (16, 76), (16 + fill, 90), (154, 217, 54), -1)
                    cv2.putText(view, "Controls: [c] calibrate  [r] recalibrate  [q] quit", (16, 112),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (170, 185, 205), 1, cv2.LINE_AA)

                cv2.imshow("AirSign 2.0 — Calibration Demo", view)
            else:
                time.sleep(0.02)

            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                last_prog = cal_wf.start(time.monotonic())
                print("Calibration started.")
            elif key == ord("r"):
                last_prog = cal_wf.recalibrate(time.monotonic())
                print("Recalibration started.")
            elif key == ord("s") and cal_wf.last_baseline is not None:
                CalibrationWorkflowV2.save_baseline_json(cal_wf.last_baseline, save_path)
                print(f"Saved numeric baseline to {save_path}")
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
