"""Windows named-mutex single-instance guard preventing duplicate camera contention."""

from __future__ import annotations

import ctypes
import logging
import sys

logger = logging.getLogger("airsign.windows.single_instance")

ERROR_ALREADY_EXISTS = 183


class SingleInstanceGuard:
    """Acquires a per-user Windows named mutex to ensure only one AirSign instance runs."""

    def __init__(self, mutex_name: str = r"Local\AirSign_SingleInstance_Mutex_v1") -> None:
        self._mutex_name = mutex_name
        self._handle: int | None = None
        self.already_running: bool = False

    def acquire(self) -> bool:
        if sys.platform != "win32":
            return True
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.CreateMutexW(None, False, self._mutex_name)
            if not handle:
                return True
            last_err = kernel32.GetLastError()
            if last_err == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                self.already_running = True
                logger.info("Another AirSign instance is already running")
                return False
            self._handle = int(handle)
            return True
        except Exception as exc:
            logger.debug("SingleInstanceGuard skipped: %s", exc)
            return True

    def release(self) -> None:
        if self._handle and sys.platform == "win32":
            try:
                ctypes.windll.kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            finally:
                self._handle = None
