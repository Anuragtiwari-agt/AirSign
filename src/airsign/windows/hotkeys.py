"""Win32 global hotkey manager using RegisterHotKey + MOD_NOREPEAT on a dedicated thread.

Uses documented user32.RegisterHotKey (never installs WH_KEYBOARD_LL hooks, so it
cannot observe ordinary typing or passwords) and cleanly unregisters on stop().
"""

from __future__ import annotations

import contextlib
import ctypes
import logging
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes

logger = logging.getLogger("airsign.windows.hotkeys")

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

_SPECIAL_VK: dict[str, int] = {
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "SPACE": 0x20,
    "ENTER": 0x0D,
    "TAB": 0x09,
    "PAUSE": 0x13,
    "HOME": 0x24,
    "END": 0x23,
    "PGUP": 0x21,
    "PGDN": 0x22,
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73,
    "F5": 0x74, "F6": 0x75, "F7": 0x76, "F8": 0x77,
    "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
}


def parse_hotkey_combo(combo: str) -> tuple[int, int]:
    """Parse e.g. 'Ctrl+Alt+Shift+P' into (win32_modifiers, vk_code)."""
    parts = [p.strip().upper() for p in combo.split("+") if p.strip()]
    if not parts:
        raise ValueError("Empty hotkey combination")

    mods = MOD_NOREPEAT
    key_token: str | None = None
    for part in parts:
        if part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "ALT":
            mods |= MOD_ALT
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part in ("WIN", "META", "SUPER"):
            mods |= MOD_WIN
        else:
            if key_token is not None:
                raise ValueError(f"Multiple primary keys in hotkey '{combo}'")
            key_token = part

    if key_token is None:
        raise ValueError(f"No primary key specified in hotkey '{combo}'")

    if key_token in _SPECIAL_VK:
        vk = _SPECIAL_VK[key_token]
    elif len(key_token) == 1 and key_token.isalnum():
        vk = ord(key_token)
    else:
        raise ValueError(f"Unsupported key '{key_token}' in hotkey '{combo}'")

    return mods, vk


class GlobalHotkeyManager:
    """Registers and dispatches system-wide Windows hotkeys safely on a background thread."""

    def __init__(self, on_hotkey: Callable[[str], None] | None = None) -> None:
        self._on_hotkey = on_hotkey
        self._bindings: dict[str, str] = {}  # action_id -> combo string
        self._id_to_action: dict[int, str] = {}
        self._registration_status: dict[str, bool] = {}
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._stop_event = threading.Event()

    @property
    def registration_status(self) -> dict[str, bool]:
        return dict(self._registration_status)

    def bind(self, action_id: str, combo: str) -> None:
        parse_hotkey_combo(combo)  # validate eagerly
        self._bindings[action_id] = combo

    def start(self) -> dict[str, bool]:
        if sys.platform != "win32":
            logger.warning("GlobalHotkeyManager requires Windows; running as no-op")
            return {k: False for k in self._bindings}
        if self._thread is not None and self._thread.is_alive():
            self.stop()

        self._stop_event.clear()
        self._ready.clear()
        self._registration_status.clear()
        self._id_to_action.clear()

        self._thread = threading.Thread(target=self._run_loop, name="AirSign-Hotkeys", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)
        return self.registration_status

    def stop(self, timeout: float = 2.0) -> None:
        self._stop_event.set()
        if sys.platform == "win32" and self._thread_id is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception as exc:
                logger.debug("PostThreadMessageW WM_QUIT error: %s", exc)
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None
            self._thread_id = None

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())

        # Ensure thread message queue exists before RegisterHotKey/PostThreadMessageW
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)

        next_id = 1
        for action_id, combo in self._bindings.items():
            try:
                mods, vk = parse_hotkey_combo(combo)
                ok = bool(user32.RegisterHotKey(None, next_id, mods, vk))
                self._registration_status[action_id] = ok
                if ok:
                    self._id_to_action[next_id] = action_id
                    logger.info("Registered global hotkey '%s' -> %s", action_id, combo)
                else:
                    err = ctypes.get_last_error()
                    logger.warning("Failed to register hotkey '%s' (%s), err=%s (may be in use)", action_id, combo, err)
                next_id += 1
            except Exception as exc:
                self._registration_status[action_id] = False
                logger.warning("Invalid hotkey '%s' (%s): %s", action_id, combo, exc)

        self._ready.set()

        try:
            while not self._stop_event.is_set():
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret <= 0:
                    break
                if msg.message == WM_HOTKEY:
                    hk_id = int(msg.wParam)
                    action = self._id_to_action.get(hk_id)
                    if action and self._on_hotkey is not None:
                        try:
                            self._on_hotkey(action)
                        except Exception as exc:
                            logger.exception("Hotkey callback error for '%s': %s", action, exc)
        finally:
            for hk_id in list(self._id_to_action):
                with contextlib.suppress(Exception):
                    user32.UnregisterHotKey(None, hk_id)
            self._id_to_action.clear()
            logger.info("Unregistered all global hotkeys")
