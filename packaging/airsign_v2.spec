# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir spec for AirSign 2.0 Windows Desktop Application.

Bundles:
  - Offline MediaPipe models (assets/models/)
  - Shutter Frame brand assets & Windows .ico (assets/brand/)
  - Entry point src/airsign/__main_v2__.py with version 2.0.0.0 metadata
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
ICON_PATH = str(ROOT / "assets" / "brand" / "airsign.ico")
VERSION_INFO_PATH = str(ROOT / "packaging" / "version_info_v2.txt")

mp_datas, mp_binaries, mp_hiddenimports = collect_all("mediapipe")

datas = [
    (str(ROOT / "assets" / "models"), "assets/models"),
    (str(ROOT / "assets" / "brand"), "assets/brand"),
    *mp_datas,
]

binaries = [
    *mp_binaries,
]

hiddenimports = [
    *mp_hiddenimports,
    "mediapipe.tasks.c",
    "matplotlib",
    "matplotlib.pyplot",
    "cv2",
    "numpy",
    "psutil",
    "PySide6.QtSvg",
    "sqlite3",
]

a = Analysis(
    [str(ROOT / "src" / "airsign" / "__main_v2__.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AirSign",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON_PATH,
    version=VERSION_INFO_PATH,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AirSign-v2",
)
