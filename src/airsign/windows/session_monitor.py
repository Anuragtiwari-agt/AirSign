"""Windows session lock/unlock monitor using WTSRegisterSessionNotification (documented Win32 API)."""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

logger = logging.getLogger("airsign.windows.session_monitor")

WM_WTSSESSION_CHANGE = 0x02B1
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
NOTIFY_FOR_THIS_SESSION = 0


class WinSessionEventFilter(QAbstractNativeEventFilter):
    """Receives WM_WTSSESSION_CHANGE on the Qt main thread to pause/resume camera on Win+L."""

    def __init__(
        self,
        hwnd: int,
        *,
        on_locked: Callable[[], None],
        on_unlocked: Callable[[], None],
    ) -> None:
        super().__init__()
        self._hwnd = hwnd
        self._on_locked = on_locked
        self._on_unlocked = on_unlocked
        self._registered = False

    def register(self) -> bool:
        if sys.platform != "win32" or not self._hwnd:
            return False
        try:
            ok = bool(ctypes.windll.wtsapi32.WTSRegisterSessionNotification(self._hwnd, NOTIFY_FOR_THIS_SESSION))
            self._registered = ok
            if ok:
                logger.info("Registered WTS session lock/unlock notifications")
            else:
                logger.warning("WTSRegisterSessionNotification returned False")
            return ok
        except Exception as exc:
            logger.debug("WTSRegisterSessionNotification skipped: %s", exc)
            return False

    def unregister(self) -> None:
        if self._registered and sys.platform == "win32" and self._hwnd:
            try:
                ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(self._hwnd)
            except Exception as exc:
                logger.debug("WTSUnRegisterSessionNotification error: %s", exc)
            finally:
                self._registered = False

    def nativeEventFilter(self, event_type, message):  # noqa: N802
        if event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_WTSSESSION_CHANGE:
                    if msg.wParam == WTS_SESSION_LOCK:
                        logger.info("Windows session LOCKED")
                        self._on_locked()
                    elif msg.wParam == WTS_SESSION_UNLOCK:
                        logger.info("Windows session UNLOCKED")
                        self._on_unlocked()
            except Exception as exc:
                logger.debug("nativeEventFilter parse error: %s", exc)
        return False, 0
