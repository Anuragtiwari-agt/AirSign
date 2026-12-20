"""Windows HKCU Run startup registration helper (no Administrator rights required)."""

from __future__ import annotations

import logging
import sys

logger = logging.getLogger("airsign.windows.startup")

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APP_VALUE = "AirSign"


def _launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    return f'"{sys.executable}" -m airsign --minimized'


def is_startup_enabled() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, _APP_VALUE)
            return True
    except FileNotFoundError:
        return False
    except Exception as exc:
        logger.debug("Failed to query startup key: %s", exc)
        return False


def set_startup_enabled(enabled: bool) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _APP_VALUE, 0, winreg.REG_SZ, _launch_command())
                logger.info("Enabled Launch at Windows Sign-in")
            else:
                try:
                    winreg.DeleteValue(key, _APP_VALUE)
                    logger.info("Disabled Launch at Windows Sign-in")
                except FileNotFoundError:
                    pass
        return True
    except Exception as exc:
        logger.warning("Failed to update startup registration: %s", exc)
        return False
