# AirSign — Webcam Gaze & Gesture Anti-Shoulder-Surfing Shield

**Version:** `1.0.0` · **Platform:** Windows 10 (22H2+) / Windows 11 (x64) · **Mode:** 100% Offline, CPU-Only

AirSign is a privacy-focused Windows desktop security application that protects sensitive on-screen content from shoulder surfing and unattended-device exposure using local webcam computer vision (MediaPipe Tasks CPU) and a Windows 11–inspired dark glassmorphism interface.

---

## Key Features
- **Extra-Person Detection:** Flags an additional viewer entering the webcam's field of view with size gating and persistence debounce.
- **Absence Auto-Shield:** Protects the screen automatically if you step away beyond a configurable grace period (works both uncalibrated and calibrated).
- **Head-Pose & Gaze Estimation:** Classifies coarse screen attention (`LOOKING_AT_SCREEN`, `LEFT`, `RIGHT`, `UP`, `DOWN`, `FACE_NOT_VISIBLE`, `UNCERTAIN`) using MediaPipe Face Landmarker + EAR blink grace + optional iris offset.
- **Open-Palm Gesture Shield:** Hold an upright open palm to trigger instant privacy protection (configurable sensitivity, dwell time, and cooldown).
- **Calibration-Driven Primary User Tracking:** Anchors to your calibrated position, scale, head pose, and eye baseline — never blindly assuming the largest face is you.
- **Multi-Monitor Protection Engine:** Borderless fullscreen frosted navy privacy overlay, overlay-based screen dimming, opt-in Windows workstation locking (`LockWorkStation`), and foreground app policy rules.
- **Emergency Controls & System Tray:** Global Win32 hotkeys (`RegisterHotKey`), live tray state icon, minimize-to-tray operation, and automatic webcam pause on Windows lock (`Win + L`).
- **100% Offline Privacy by Design:** Zero network connections, zero telemetry, zero webcam image/video storage, and SHA-256 verified local `.task`/`.tflite` models.

---

## Quick Start (Windows Installer)
1. Run **`AirSign-Setup-1.0.0.exe`** (no Administrator rights required; installs to `%LOCALAPPDATA%\Programs\AirSign`).
2. Review the Privacy & Permissions summary and choose optional Desktop shortcut / Launch-at-Sign-in tasks.
3. Launch **AirSign** from the Start Menu or Desktop.
4. *(Recommended)* Open **Live Monitor** and click **Calibrate Primary User** once while looking at the center of your screen.

## Default Global Hotkeys
| Shortcut | Action |
| --- | --- |
| `Ctrl + Alt + Shift + P` | Panic Privacy Overlay (manual latch) |
| `Ctrl + Alt + Shift + D` | Recover / Dismiss Shield |
| `Ctrl + Alt + Shift + L` | Manual Windows Workstation Lock |
| `Ctrl + Alt + Shift + S` | Pause / Resume Monitoring |

---

## Building from Source
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ui]"
.\.venv\Scripts\python.exe scripts\download_models.py
.\.venv\Scripts\python.exe -m pytest -v
.\scripts\build_windows.ps1
```
To compile the Windows installer (requires Inno Setup 6):
```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\installer.iss
```

---

## Documentation
- [USER_GUIDE.md](USER_GUIDE.md) — Setup, calibration, protection settings & troubleshooting
- [PRIVACY_POLICY.md](PRIVACY_POLICY.md) — Offline guarantees, data stored locally, permissions
- [CHANGELOG.md](CHANGELOG.md) — Release history
- [RELEASE_NOTES.md](RELEASE_NOTES.md) — `v1.0.0` highlights, verification & known limits
- Architecture & QA docs: `PROJECT_REQUIREMENTS.md`, `SYSTEM_ARCHITECTURE.md`, `TECHNICAL_DESIGN.md`, `TEST_REPORT.md`, `BUG_REPORT.md`, `PERFORMANCE_REPORT.md`, `SECURITY_AUDIT.md`, `TEST_COVERAGE_REPORT.md`
