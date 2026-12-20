# Changelog

All notable changes to **AirSign** are documented in this file.

## [1.0.0] — 2026-12-20
### Added
- **Single-Instance Guard** (`src/airsign/windows/single_instance.py`) preventing duplicate instances and webcam contention.
- **Windows Installer (`packaging/installer.iss`):** Inno Setup 6 per-user installer (`AirSign-Setup-1.0.0.exe`) with Privacy & Permissions summary, optional Desktop shortcut, optional opt-in Launch-at-Sign-in task, and uninstall data-preservation prompt.
- **Session Lock / Unlock Integration (`BUG-004`):** `WinSessionEventFilter` (`WTSRegisterSessionNotification`) automatically pauses webcam capture on `Win + L` and resumes cleanly on unlock.
- **Crash Logging & First-Run Init:** Ensures `%LOCALAPPDATA%\AirSign\` exists on launch and records unexpected fatal tracebacks to `logs\crash.log`.
- **Release Documentation:** `README.md`, `USER_GUIDE.md`, `PRIVACY_POLICY.md`, `CHANGELOG.md`, `RELEASE_NOTES.md`, plus Phase 5 QA reports.

### Fixed
- **`BUG-004` (Medium):** Webcam capture now pauses cleanly on Windows lock (`Win + L`).
- **`BUG-005` (Low):** `LiveMonitorPage` explicitly pauses preview frame copies on taskbar minimize (`MainWindow.changeEvent`).
- **`BUG-006` (Medium):** Added strict bounds clamping in `ConfigStore` against tampered/corrupted JSON thresholds, opacity, and retention days.
- **`BUG-007` (Low):** Reordered `FrameQuality` checks so solid bright frames report `OVEREXPOSED` instead of `FLAT_SIGNAL`.

---

## [0.4.2] — 2026-12-20
### Fixed
- **`BUG-003` (High):** Uncalibrated mode now still detects unambiguous **0-face (away)** and **2+ face (extra viewer)** threats without auto-promoting a single face as the calibrated primary user.
- Eliminated 10×/sec overlay show log spam via idempotent fast-path in `OverlayManager.show()`.
- Prevented `Rescan Cameras` from briefly interrupting the live webcam stream.

---

## [0.4.1] — 2026-12-20
### Added
- Windows EXE version resource metadata (`packaging/version_info.txt`) and headless `--self-test` verification flag.
### Fixed
- **`BUG-001` (Critical):** Removed `"matplotlib"` from PyInstaller `excludes` (required by `mediapipe` drawing utilities).
- **`BUG-002` (Critical):** Added `collect_all("mediapipe")` in `packaging/airsign.spec` to bundle `mediapipe.tasks.c` and native DLLs.

---

## [0.2.0] — 2026-12-20
### Added
- **Phase 1:** Complete architecture & planning suite (10 Markdown specs).
- **Phase 2:** Offline CPU-only MediaPipe computer vision engine (`VisionEngine`, webcam manager, face tracker, head-pose/EAR/iris gaze estimator, open-palm gesture recognizer, calibration workflow, 6 standalone demos).
- **Phase 3:** Privacy Protection Engine (`PrivacyEngine` 7-state FSM, risk scoring, anti-loop guard, multi-monitor `OverlayManager`, `ScreenController`, opt-in `LockController`, `WindowController`, `ActionManager`, Win32 `GlobalHotkeyManager`, 6 standalone demos).
- **Phase 4:** Complete PySide6 Windows 11 dark glassmorphism desktop UI (8 wired pages, System Tray, SQLite WAL activity log, atomic JSON config store) and **Shutter Frame** brand kit + `airsign.ico`.
