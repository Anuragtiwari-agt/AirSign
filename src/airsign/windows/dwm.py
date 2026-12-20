"""Windows DWM styling helpers (immersive dark mode, rounded corners, optional Mica backdrop)."""

from __future__ import annotations

import ctypes
import logging
import sys

logger = logging.getLogger("airsign.windows.dwm")

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2


def apply_windows_styling(hwnd: int) -> None:
    """Apply subtle Windows 11 dark mode and rounded corners safely (no-op on older OS)."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark))
        corner = ctypes.c_int(DWMWCP_ROUND)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner), ctypes.sizeof(corner))
    except Exception as exc:
        logger.debug("DWM styling skipped: %s", exc)
