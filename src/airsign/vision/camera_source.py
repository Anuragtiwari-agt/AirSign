"""OpenCV camera source wrapper with DirectShow primary & MSMF fallback on Windows."""

from __future__ import annotations

import logging
import sys
from typing import Any

import cv2

from airsign.core.events import CameraDeviceInfo
from airsign.vision.camera_discovery import discover_cameras

logger = logging.getLogger("airsign.vision.camera_source")


class OpenCVCameraSource:
    """Implements CameraSource protocol using OpenCV VideoCapture."""

    def __init__(self) -> None:
        self._cap: cv2.VideoCapture | None = None
        self._active_backend: str = "NONE"

    def list_devices(self) -> list[CameraDeviceInfo]:
        return discover_cameras()

    def open(self, device_index: int, width: int, height: int, fps: int) -> bool:
        self.release()
        backends = (
            [(cv2.CAP_DSHOW, "DSHOW"), (cv2.CAP_MSMF, "MSMF")]
            if sys.platform == "win32"
            else [(cv2.CAP_ANY, "ANY")]
        )

        for backend_id, backend_name in backends:
            cap = cv2.VideoCapture(device_index, backend_id)
            if not cap.isOpened():
                cap.release()
                continue

            # Reduce driver internal ring buffer to minimize capture latency
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(width))
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(height))
            cap.set(cv2.CAP_PROP_FPS, float(fps))

            # Quick warmup read check
            ret, frame = cap.read()
            if not ret or frame is None:
                logger.debug("Backend %s opened index %d but returned no frame", backend_name, device_index)
                cap.release()
                continue

            self._cap = cap
            self._active_backend = backend_name
            actual_w, actual_h, actual_fps = self.get_properties()
            logger.info(
                "Opened camera %d via %s (requested %dx%d@%dfps, negotiated %dx%d@%.1ffps)",
                device_index,
                backend_name,
                width,
                height,
                fps,
                actual_w,
                actual_h,
                actual_fps,
            )
            return True

        logger.warning("Failed to open camera index %d on any backend", device_index)
        return False

    def read(self) -> tuple[bool, Any]:
        if self._cap is None or not self._cap.isOpened():
            return False, None
        try:
            return self._cap.read()
        except Exception as exc:
            logger.warning("Camera read exception: %s", exc)
            return False, None

    def is_opened(self) -> bool:
        return bool(self._cap is not None and self._cap.isOpened())

    def get_properties(self) -> tuple[int, int, float]:
        if self._cap is None or not self._cap.isOpened():
            return 0, 0, 0.0
        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(self._cap.get(cv2.CAP_PROP_FPS))
        return w, h, fps

    def release(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception as exc:
                logger.debug("Error releasing VideoCapture: %s", exc)
            finally:
                self._cap = None
                self._active_backend = "NONE"
