"""AirSign 2.0 Windows integration helpers (displays, idle, notifications, safe shutdown).

Uses documented, least-privilege user-mode Win32 / Qt APIs only. Never installs
keyboard hooks, kernel drivers, or BlockInput().
"""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass

from airsign.protection.lock_controller import LockController
from airsign.windows.hotkeys import GlobalHotkeyManager
from airsign.windows.session_monitor import WinSessionEventFilter
from airsign.windows.single_instance import SingleInstanceGuard
from airsign.windows.startup import is_startup_enabled, set_startup_enabled

logger = logging.getLogger("airsign.windows.system_integration")

__all__ = [
    "DisplayInfo",
    "GlobalHotkeyManager",
    "LockController",
    "ShutdownCoordinator",
    "SingleInstanceGuard",
    "WinSessionEventFilter",
    "WindowsNotifier",
    "enumerate_displays",
    "get_idle_seconds",
    "is_startup_enabled",
    "set_startup_enabled",
]


@dataclass(frozen=True, slots=True)
class DisplayInfo:
    index: int
    name: str
    x: int
    y: int
    width: int
    height: int
    is_primary: bool
    dpi_scale: float = 1.0


def enumerate_displays() -> tuple[DisplayInfo, ...]:
    """Enumerate connected displays using Qt screens with Win32 EnumDisplayMonitors fallback."""
    try:
        from PySide6.QtGui import QGuiApplication

        if QGuiApplication.instance() is not None:
            screens = QGuiApplication.screens()
            primary = QGuiApplication.primaryScreen()
            if screens:
                out: list[DisplayInfo] = []
                for idx, sc in enumerate(screens):
                    g = sc.geometry()
                    out.append(
                        DisplayInfo(
                            index=idx,
                            name=sc.name() or f"Display-{idx + 1}",
                            x=g.x(),
                            y=g.y(),
                            width=g.width(),
                            height=g.height(),
                            is_primary=(sc == primary) or (primary is None and idx == 0),
                            dpi_scale=round(float(sc.devicePixelRatio() or 1.0), 2),
                        )
                    )
                return tuple(out)
    except Exception as exc:
        logger.debug("Qt screen enumeration skipped: %s", exc)

    if sys.platform == "win32":
        try:
            from ctypes import wintypes

            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", wintypes.LONG),
                    ("top", wintypes.LONG),
                    ("right", wintypes.LONG),
                    ("bottom", wintypes.LONG),
                ]

            results: list[DisplayInfo] = []
            MonitorEnumProc = ctypes.WINFUNCTYPE(  # noqa: N806
                wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM
            )

            def _cb(_hm, _hdc, rect_ptr, _lparam):
                r = rect_ptr.contents
                idx = len(results)
                results.append(
                    DisplayInfo(
                        index=idx,
                        name=f"WinDisplay-{idx + 1}",
                        x=int(r.left),
                        y=int(r.top),
                        width=int(r.right - r.left),
                        height=int(r.bottom - r.top),
                        is_primary=(r.left == 0 and r.top == 0),
                    )
                )
                return True

            ctypes.windll.user32.EnumDisplayMonitors(None, None, MonitorEnumProc(_cb), 0)
            if results:
                return tuple(results)
        except Exception as exc:
            logger.debug("Win32 EnumDisplayMonitors failed: %s", exc)

    return ()


def get_idle_seconds() -> float:
    """Query seconds since last keyboard/mouse input via GetLastInputInfo (standard user)."""
    if sys.platform != "win32":
        return 0.0
    try:
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        tick_now = int(ctypes.windll.kernel32.GetTickCount64() & 0xFFFFFFFF)
        elapsed_ms = (tick_now - int(info.dwTime)) & 0xFFFFFFFF
        return max(0.0, elapsed_ms / 1000.0)
    except Exception as exc:
        logger.debug("GetLastInputInfo failed: %s", exc)
        return 0.0


class WindowsNotifier:
    """Rate-limited notification dispatcher delegating to tray icon or custom sink."""

    def __init__(
        self,
        *,
        sink: Callable[[str, str, str], None] | None = None,
        min_interval_s: float = 3.0,
        enabled: bool = True,
    ) -> None:
        self._sink = sink
        self._min_interval_s = max(0.0, min_interval_s)
        self._enabled = enabled
        self._last_sent: dict[str, float] = {}
        self.sent_count: int = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled

    def set_sink(self, sink: Callable[[str, str, str], None] | None) -> None:
        self._sink = sink

    def notify(self, title: str, message: str, *, severity: str = "info", ts_mono: float = 0.0) -> bool:
        """Emit notification (title, message, severity) if enabled and not rate-limited."""
        if not self._enabled:
            return False
        key = f"{severity}:{title}"
        last = self._last_sent.get(key)
        if last is not None and ts_mono > 0.0 and (ts_mono - last) < self._min_interval_s:
            return False
        if ts_mono > 0.0:
            self._last_sent[key] = ts_mono
        self.sent_count += 1
        if self._sink is not None:
            try:
                self._sink(title, message, severity)
            except Exception as exc:
                logger.debug("Notification sink failed safely: %s", exc)
                return False
        else:
            logger.info("[NOTIFY:%s] %s — %s", severity.upper(), title, message)
        return True

    def notify_error(self, message: str, *, ts_mono: float = 0.0) -> bool:
        return self.notify("AirSign Error", message, severity="error", ts_mono=ts_mono)


class ShutdownCoordinator:
    """LIFO safe cleanup registry guaranteeing overlays/hotkeys/cameras release cleanly."""

    def __init__(self) -> None:
        self._hooks: list[tuple[str, Callable[[], None]]] = []
        self._completed: bool = False

    def register(self, name: str, fn: Callable[[], None]) -> None:
        self._hooks.append((name, fn))

    @property
    def completed(self) -> bool:
        return self._completed

    def run_all(self) -> list[str]:
        """Run all registered cleanup hooks in LIFO order; never raises."""
        errors: list[str] = []
        while self._hooks:
            name, fn = self._hooks.pop()
            try:
                fn()
                logger.info("Shutdown hook completed: %s", name)
            except Exception as exc:
                msg = f"{name}: {exc}"
                logger.exception("Shutdown hook failed safely: %s", msg)
                errors.append(msg)
        self._completed = True
        return errors
