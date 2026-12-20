"""Windows workstation lock controller using documented user32.LockWorkStation().

Safety invariants:
  - Automatic locks triggered by PrivacyEngine are BLOCKED unless allow_auto_os_lock=True.
  - Manual lock requests (hotkey / explicit user button) always remain available.
  - Cooldown guard prevents rapid repeated lock attempts.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from typing import Protocol

logger = logging.getLogger("airsign.protection.lock_controller")


class OsLockBackend(Protocol):
    def lock(self) -> bool: ...


class WindowsLockBackend:
    """Calls documented Win32 user32.LockWorkStation()."""

    def lock(self) -> bool:
        if sys.platform != "win32":
            logger.warning("LockWorkStation is only supported on Windows")
            return False
        try:
            ok = bool(ctypes.windll.user32.LockWorkStation())
            if not ok:
                err = ctypes.get_last_error()
                logger.error("LockWorkStation() returned False (last_error=%s)", err)
            return ok
        except Exception as exc:
            logger.exception("LockWorkStation() raised exception: %s", exc)
            return False


class LockController:
    """Safe wrapper enforcing explicit opt-in for automatic OS locks and cooldown guards."""

    def __init__(
        self,
        *,
        allow_auto_os_lock: bool = False,
        cooldown_s: float = 10.0,
        backend: OsLockBackend | None = None,
    ) -> None:
        self._allow_auto = allow_auto_os_lock
        self._cooldown_s = max(1.0, cooldown_s)
        self._backend: OsLockBackend = backend if backend is not None else WindowsLockBackend()
        self._last_attempt_ts: float = -1e9
        self.lock_attempts: int = 0
        self.lock_successes: int = 0

    @property
    def allow_auto_os_lock(self) -> bool:
        return self._allow_auto

    def set_allow_auto_os_lock(self, enabled: bool) -> None:
        self._allow_auto = enabled
        logger.info("Automatic Windows OS lock policy set to %s", enabled)

    def lock_workstation(self, *, manual: bool = False, now_mono: float | None = None) -> tuple[bool, str]:
        """Attempt to lock Windows session. Returns (success, status_reason)."""
        now = time.monotonic() if now_mono is None else now_mono

        if not manual and not self._allow_auto:
            logger.info("Blocked automatic OS lock (allow_auto_os_lock is False)")
            return False, "auto_lock_disabled"

        if (now - self._last_attempt_ts) < self._cooldown_s:
            logger.warning("Skipped OS lock request due to cooldown (%.1fs)", self._cooldown_s)
            return False, "cooldown_active"

        self._last_attempt_ts = now
        self.lock_attempts += 1
        ok = self._backend.lock()
        if ok:
            self.lock_successes += 1
            logger.info("Windows workstation lock invoked (manual=%s)", manual)
            return True, "locked"
        return False, "os_lock_failed"
