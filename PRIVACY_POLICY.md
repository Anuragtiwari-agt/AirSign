# AirSign Privacy Policy

**Effective Date:** December 20, 2026 · **Applies to:** AirSign for Windows (`v1.0.0`)

## Our Core Commitment
AirSign operates **100% offline** on your local computer. **We do not collect, transmit, sell, or store any personal data, webcam video, images, or biometric templates.**

---

## 1. Camera & Computer Vision Processing
- All face detection, primary-user tracking, head-pose/gaze estimation, and hand-gesture recognition run **locally on your CPU** using bundled MediaPipe models.
- Raw webcam frames exist strictly in volatile RAM during analysis and are discarded immediately.
- AirSign **never** records, saves, caches, screenshots, or uploads webcam frames or video clips.
- Primary-user tracking relies purely on temporary spatial geometry (bounding-box position and relative scale) plus your optional neutral baseline angles — **no facial recognition embeddings or biometric identity templates** are ever generated or saved.

## 2. Zero Network & Zero Telemetry
- AirSign opens **zero outbound internet connections** at runtime.
- There is no analytics SDK, no advertising tracker, no cloud sync, no remote alerting, and no automatic telemetry reporting.
- You can verify this anytime by blocking `AirSign.exe` in Windows Defender Firewall — every feature continues operating identically.

## 3. What Is Stored Locally on Your Device
Only the following minimal files are stored inside `%LOCALAPPDATA%\AirSign\`:
- `config.json` (+ `config.json.bak`) — your chosen settings, hotkeys, app policy lists, and calibration offsets (numeric baseline values only).
- `airsign.db` — minimal event timeline metadata (timestamp, event category, threat level, action taken, short description). No images, landmarks, or raw window titles are recorded.
- `logs\airsign.log` — rotating technical diagnostics with your home directory path redacted as `<USER_HOME>`.

You can inspect, export, clear, or delete all local data anytime via **Settings → Open Data Folder** or **Activity → Clear History**.

## 4. Windows Permissions Used
- **Webcam Access:** Needed solely for local real-time privacy detection. Automatically paused when Windows locks (`Win + L`).
- **Standard User Privileges:** AirSign installs per-user and never requests Administrator elevation.
- **Global Hotkeys:** Uses documented Win32 `RegisterHotKey` strictly for the 4 configured shortcut combinations — AirSign never installs keyboard hooks and cannot observe ordinary typing or passwords.
- **Foreground Process Name:** Optionally checks the active app's executable filename (e.g., `zoom.exe`) locally to apply your Protected/Excluded app policy.
- **Optional Startup Entry:** Added to `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` *only* when you explicitly opt in.

## 5. Contact & Verification
AirSign is designed to be auditable offline. See [SECURITY_AUDIT.md](SECURITY_AUDIT.md) for the automated static scan and live network-socket verification results.
