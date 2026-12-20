"""Phase 2 Demo 6 — Full Interactive Calibration & Recalibration Workflow.

Controls:
  c        Start calibration / recalibration
  s        Save calibrated VisionConfig to %LOCALAPPDATA%\\AirSign\\config.json
  q / ESC  Quit cleanly
"""

from __future__ import annotations

import time

import cv2

from airsign.core.config import VisionConfig
from airsign.core.enums import CalibrationStatus
from airsign.core.logging_setup import configure_logging
from airsign.core.paths import get_config_path
from airsign.vision.engine import VisionEngine
from airsign.vision.overlay_draw import draw_analysis_overlay


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg_path = get_config_path()
    cfg = VisionConfig.load_json(cfg_path) if cfg_path.exists() else VisionConfig()
    last_printed_status: CalibrationStatus | None = None

    with VisionEngine(cfg, enable_preview=True) as engine:
        engine.start_calibration()
        print("Calibration started automatically. Press 'c' to recalibrate, 's' to save, 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            prog = engine.get_calibration_progress()
            if prog is not None and prog.status != last_printed_status:
                last_printed_status = prog.status
                if prog.status == CalibrationStatus.COMPLETED and prog.profile is not None:
                    p = prog.profile
                    print(
                        f"[CALIBRATED] anchor=({p.primary_cx:.2f}, {p.primary_cy:.2f}) "
                        f"pose=(yaw={p.base_yaw_deg:+.1f}, pitch={p.base_pitch_deg:+.1f}) "
                        f"ear={p.base_ear:.2f} iris=({p.base_iris_h_ratio:.2f},{p.base_iris_v_ratio:.2f}) "
                        f"light={p.lighting_condition.value} align='{p.camera_alignment_hint}'"
                    )
                else:
                    print(f"[{prog.status.value}] {prog.message}")

            if pkt is not None:
                view = draw_analysis_overlay(
                    pkt.frame,
                    engine.get_latest_analysis(),
                    cal_progress=prog,
                    title="Calibration",
                )
                cv2.imshow("AirSign — Calibration Demo", view)
            else:
                time.sleep(0.02)

            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                engine.start_calibration()
                last_printed_status = None
            if key == ord("s"):
                engine.config.save_json(cfg_path)
                print(f"[SAVED] Configuration written to {cfg_path}")
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
