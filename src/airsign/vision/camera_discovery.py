"""Windows-friendly webcam discovery returning human-readable names and indices."""

from __future__ import annotations

import json
import logging
import subprocess
import sys

import cv2

from airsign.core.events import CameraDeviceInfo

logger = logging.getLogger("airsign.vision.camera_discovery")


def _query_windows_camera_names() -> list[str]:
    """Query active imaging/camera device FriendlyNames via Windows PnP PowerShell."""
    if sys.platform != "win32":
        return []
    ps_cmd = (
        "Get-PnpDevice -PresentOnly -Class Camera,Image -ErrorAction SilentlyContinue "
        "| Select-Object -ExpandProperty FriendlyName "
        "| ConvertTo-Json -Compress"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=3.0,
            check=False,
        )
        raw = res.stdout.strip()
        if not raw:
            return []
        parsed = json.loads(raw)
        if isinstance(parsed, str):
            return [parsed]
        if isinstance(parsed, list):
            return [str(item) for item in parsed if item]
    except Exception as exc:
        logger.debug("Windows PnP camera name lookup unavailable: %s", exc)
    return []


def discover_cameras(max_probe: int = 5, *, active_index: int | None = None) -> list[CameraDeviceInfo]:
    """Discover usable local webcams without hanging on non-existent indices.

    Pairs Windows PnP friendly names (best-effort) with OpenCV index probing.
    When active_index is provided, skips re-opening that index so a live
    CaptureWorker stream is not interrupted or briefly disconnected.
    """
    friendly_names = _query_windows_camera_names()
    found: list[CameraDeviceInfo] = []

    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    backend_label = "DSHOW" if sys.platform == "win32" else "ANY"

    for idx in range(max_probe):
        if active_index is not None and idx == active_index:
            name = friendly_names[idx] if idx < len(friendly_names) else f"Camera {idx}"
            found.append(CameraDeviceInfo(index=idx, name=name, backend=backend_label))
            continue
        cap = cv2.VideoCapture(idx, backend)
        try:
            if not cap.isOpened():
                # Fallback probe on MSMF only for index 0-1 to keep scan fast
                if sys.platform == "win32" and idx < 2:
                    cap.release()
                    cap = cv2.VideoCapture(idx, cv2.CAP_MSMF)
                    if not cap.isOpened():
                        continue
                    cur_backend = "MSMF"
                else:
                    continue
            else:
                cur_backend = backend_label

            # Confirm at least one frame reads or camera reports valid positive width
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            if width <= 0:
                ret, frame = cap.read()
                if not ret or frame is None:
                    continue

            name = friendly_names[idx] if idx < len(friendly_names) else f"Camera {idx}"
            found.append(CameraDeviceInfo(index=idx, name=name, backend=cur_backend))
        except Exception as exc:
            logger.debug("Error probing camera index %d: %s", idx, exc)
        finally:
            cap.release()

    logger.info("Discovered %d webcam(s): %s", len(found), [(c.index, c.name) for c in found])
    return found
