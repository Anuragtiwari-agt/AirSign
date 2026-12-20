"""Phase 2 Demo 1 — Standalone Webcam Preview & Camera Discovery.

Controls:
  q / ESC  Quit cleanly
  c        Cycle discovered cameras
"""

from __future__ import annotations

import time

import cv2

from airsign.core.config import CameraConfig
from airsign.core.logging_setup import configure_logging
from airsign.vision.camera_discovery import discover_cameras
from airsign.vision.capture_worker import CaptureWorker
from airsign.vision.frame_slot import LatestFrameSlot, PreviewFrameSlot
from airsign.vision.overlay_draw import CYAN, NAVY, SLATE, WHITE


def main() -> int:
    configure_logging("INFO", log_to_file=False)
    cameras = discover_cameras()
    if not cameras:
        print("No webcams detected. Connect a camera and retry.")
        return 1

    cam_idx_pos = 0
    cfg = CameraConfig(device_index=cameras[0].index, device_name=cameras[0].name)
    inf_slot = LatestFrameSlot()
    prev_slot = PreviewFrameSlot(initially_enabled=True)
    worker = CaptureWorker(cfg, inf_slot, prev_slot)
    worker.start()

    print(f"Starting webcam preview on [{cfg.device_index}] {cfg.device_name}. Press 'q' to quit, 'c' to switch camera.")
    try:
        while True:
            pkt = prev_slot.peek()
            status = worker.last_status
            if pkt is not None:
                canvas = pkt.frame.copy()
                cv2.rectangle(canvas, (8, 8), (380, 74), NAVY, -1)
                cv2.rectangle(canvas, (8, 8), (380, 74), CYAN, 1)
                if status is not None:
                    cv2.putText(canvas, f"{status.device_name} | {status.state.value}", (16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.48, CYAN, 1, cv2.LINE_AA)
                    cv2.putText(
                        canvas,
                        f"{status.width}x{status.height} | {status.actual_fps:.1f} FPS | Lum={status.mean_luminance:.0f} ({status.quality.value})",
                        (16, 56),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        WHITE,
                        1,
                        cv2.LINE_AA,
                    )
                else:
                    cv2.putText(canvas, "Initializing camera...", (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, SLATE, 1, cv2.LINE_AA)
                cv2.imshow("AirSign — Webcam Preview", canvas)
            else:
                time.sleep(0.02)

            key = cv2.waitKey(15) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c") and len(cameras) > 1:
                from dataclasses import replace

                cam_idx_pos = (cam_idx_pos + 1) % len(cameras)
                next_cam = cameras[cam_idx_pos]
                cfg = replace(cfg, device_index=next_cam.index, device_name=next_cam.name)
                worker.reconfigure(cfg)
                print(f"Switched to camera [{cfg.device_index}] {cfg.device_name}")
    finally:
        worker.stop()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
