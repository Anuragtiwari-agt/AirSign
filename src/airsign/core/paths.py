"""Centralized resource & writable user-data path resolution.

Supports both source execution and future PyInstaller --onedir frozen builds
(sys._MEIPASS) while keeping mutable files under %LOCALAPPDATA%\\AirSign.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_app_root() -> Path:
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    # src/airsign/core/paths.py -> repo root is 3 parents up
    return Path(__file__).resolve().parents[3]


def get_models_dir() -> Path:
    return get_app_root() / "assets" / "models"


def get_user_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) / "AirSign" if local_app_data else Path.home() / ".airsign"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_logs_dir() -> Path:
    logs = get_user_data_dir() / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    return logs


def get_config_path() -> Path:
    return get_user_data_dir() / "config.json"


def redact_user_path(text: str) -> str:
    """Replace user home directory prefix in log messages for privacy hygiene."""
    home = str(Path.home())
    if home and home in text:
        return text.replace(home, "<USER_HOME>")
    return text
