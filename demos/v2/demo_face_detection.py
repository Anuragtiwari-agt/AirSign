"""AirSign 2.0 Demo 1 — Multi-Face Detection & Environment Health Monitor.

Shows MediaPipe BlazeFace multi-face detections plus temporal lighting,
camera obstruction, and frozen-frame diagnostics (CPU-only, zero saved frames).

Controls: q / ESC to quit.
"""

from __future__ import annotations

import time

import cv2

from airsign.core.config import VisionConfig
from airsign.core.enums import FrameQuality
from airsign.core.logging_setup import configure_logging
from airsign.vision.engine import VisionEngine
from airsign.vision.frame_quality import EnvironmentMonitor


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cfg = VisionConfig()
    env_mon = EnvironmentMonitor(cfg.camera)

    with VisionEngine(
        cfg,
        enable_preview=True,
        enable_face=True,
        enable_landmarker=False,
        enable_hands=False,
    ) as engine:
        print("AirSign 2.0 Face Detection + Environment Demo (CPU). Press 'q' to quit.")
        while True:
            pkt = engine.get_preview_frame()
            if pkt is not None:
                view = pkt.frame.copy()
                h, w = view.shape[:2]
                health = env_mon.update(view, pkt.ts_mono)
                analysis = engine.get_latest_analysis()
                faces = analysis.observation.faces if analysis is not None else ()

                for i, face in enumerate(faces):
                    x1 = int(face.box.x1 * w)
                    y1 = int(face.box.y1 * h)
                    x2 = int(face.box.x2 * w)
                    y2 = int(face.box.y2 * h)
                    cv2.rectangle(view, (x1, y1), (x2, y2), (255, 200, 85), 2)
                    cv2.putText(
                        view,
                        f"Face {i + 1} ({face.confidence:.2f})",
                        (x1, max(18, y1 - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (255, 200, 85),
                        1,
                        cv2.LINE_AA,
                    )

                diag = health.diagnostics
                q_color = (85, 217, 54) if diag.quality == FrameQuality.OK else (92, 93, 255)
                cv2.rectangle(view, (8, 8), (w - 8, 92), (18, 12, 8), -1)
                cv2.putText(
                    view,
                    f"AirSign 2.0 | Faces: {len(faces)} | Quality: {diag.quality.value} ({health.quality_score:.2f})",
                    (16, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    q_color,
                    1,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    view,
                    f"Lum: {diag.mean_luminance:.1f}  Std: {diag.luminance_std:.1f}  Contrast: {diag.contrast_score:.1f}",
                    (16, 54),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.46,
                    (220, 225, 235),
                    1,
                    cv2.LINE_AA,
                )
                if health.warning:
                    cv2.putText(
                        view,
                        f"WARN: {health.warning}",
                        (16, 78),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.46,
                        (89, 189, 243),
                        1,
                        cv2.LINE_AA,
                    )
                else:
                    fps = analysis.observation.effective_fps if analysis is not None else 0.0
                    inf_ms = analysis.observation.inference_ms if analysis is not None else 0.0
                    cv2.putText(
                        view,
                        f"CPU inference: {inf_ms:.1f} ms | Effective FPS: {fps:.1f}",
                        (16, 78),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.46,
                        (180, 195, 215),
                        1,
                        cv2.LINE_AA,
                    )
                cv2.imshow("AirSign 2.0 — Face Detection & Environment", view)
            else:
                time.sleep(0.02)
            if (cv2.waitKey(15) & 0xFF) in (ord("q"), 27):
                break
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
