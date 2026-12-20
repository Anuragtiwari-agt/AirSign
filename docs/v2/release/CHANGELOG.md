# Changelog

## [2.0.0] — 2026-12-20
### Added
- **AirSign 2.0 Computer Vision Engine:** `EnvironmentMonitor` (lighting, obstruction persistence, MAD camera-freeze detection), `FaceTrackerV2` (persistent ephemeral IDs, Entry/Exit events, unique visitor counter), `shoulder_surf.py` (coarse observer orientation with non-proof disclaimer), `AttentionAnalyzer` (EAR hysteresis blink counting/BPM, sustained eye closure, `UNCERTAIN` on degraded/frozen frames), `GestureRecognizerV2` (all 5 gestures: `OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, `HAND_WAVE`), `CalibrationWorkflowV2`, and 5 runnable demos under `demos/v2/`.
- **Risk Engine, App Guard & Automation:** `RiskEngineV2` (`0–100` heuristic score, `LOW/ELEVATED/HIGH/CRITICAL`, Levels `0–4`, correlated signal de-duplication, hysteresis + recovery countdown, explicit opt-in Level 4 auto-lock gate), `OverlayManagerV2` (fade-in animation, countdown bar, `emergency_dismiss()`), `QuickShieldWidget`, `AppGuard`, `AutomationController` (Work, Strict, Meeting, Presentation, Maximum Privacy, Custom profiles, schedules, idle protection), `WindowsNotifier`, `ShutdownCoordinator`, and `PrivacyOrchestratorV2`.
- **Complete 13-View PySide6 Desktop UI:** Overview, Live Monitor, Privacy Radar, Detection Engine, Protection Center, App Guard, Gesture Studio, Automation, Activity Center, Performance, Privacy Center (with live Privacy Self-Audit), Settings, and About.
- **10-Step First-Run Setup Wizard:** Guided onboarding persisted to `onboarding_v2.json`.
- **QA & Security Validation:** 91 passing automated tests (`82%` coverage), real hardware benchmark, static AST security audit, and 7 QA reports in `docs/v2/qa/`.
- **Windows Packaging:** `packaging/airsign_v2.spec`, `packaging/installer_v2.iss`, `packaging/version_info_v2.txt`, and `AirSign-Setup-2.0.0.exe`.

### Fixed
- `V2-BUG-001`: Uncalibrated lone user no longer increments `total_unique_secondary_visitors`.
- `V2-BUG-002`: Fixed `apply_windows_styling` import in `main_window_v2.py`.
- `V2-BUG-003`: Fixed `checksums.json` dict parsing in `about_page.py`.
- `V2-BUG-004`: Changed `telemetry_updated` and `camera_list_updated` from `Signal(dict)`/`Signal(list)` to `Signal(object)` to preserve enum types in PySide6.
- `V2-BUG-005`: Passed `QColor` to `QTableWidgetItem.setForeground()` in `privacy_center_page.py`.
- `V2-BUG-006`: Styled dark `#v2NavHost` / `#v2PageScrollHost` scroll viewports and widened sidebar to `246 px`.

## [1.0.0] — Initial Release
- Offline CPU MediaPipe MVP, Shutter Frame brand identity, Phase 3 privacy engine, Phase 4 8-view UI, Phase 5 QA, and Inno Setup `1.0.0` installer.
