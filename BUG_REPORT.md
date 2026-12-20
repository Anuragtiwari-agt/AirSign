# AirSign — Bug Report & Resolution Log

**Document ID:** AIRSIGN-QA-BUG-001  
**Date:** 2026-12-20

All defects discovered across packaging, live testing, and Phase 5 QA are logged below with root cause, fix, and regression test status.

---

## Summary

| Severity | Found | Fixed in Source | Pending Rebuild | Open |
| --- | --- | --- | --- | --- |
| Critical | 2 | 2 | 0 | 0 |
| High | 1 | 1 | 0 | 0 |
| Medium | 3 | 3 | 2 (`BUG-004`, `BUG-006`) | 0 |
| Low | 2 | 2 | 2 (`BUG-005`, `BUG-007`) | 0 |

---

## Detailed Defect Log

### `BUG-001` — Frozen EXE crashed on launch: `ModuleNotFoundError: No module named 'matplotlib'`
- **Severity:** Critical
- **Found:** Phase 4 packaging launch (`v0.2.0`)
- **Root Cause:** `packaging/airsign.spec` explicitly listed `"matplotlib"` in `excludes`, but `mediapipe 0.10.35` imports `matplotlib` inside `mediapipe/tasks/python/vision/drawing_utils.py`.
- **Fix:** Removed `"matplotlib"` from `excludes` and added `matplotlib` / `matplotlib.pyplot` to `hiddenimports` in [airsign.spec](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/packaging/airsign.spec).
- **Regression Verification:** Frozen `AirSign.exe --self-test` exits `0` (`v0.4.1`, `v0.4.2`).

### `BUG-002` — Frozen EXE crashed initializing FaceDetector: `No module named 'mediapipe.tasks.c'`
- **Severity:** Critical
- **Found:** Phase 4 frozen `--self-test` (`v0.4.1`)
- **Root Cause:** `mediapipe 0.10.35` dynamically loads its native C bindings via `importlib.resources.files('mediapipe.tasks.c')`, which static PyInstaller import analysis missed.
- **Fix:** Added `collect_all("mediapipe")` in [airsign.spec](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/packaging/airsign.spec) bundling all MediaPipe Python modules, data files, and native DLLs.
- **Regression Verification:** Frozen `AirSign.exe --self-test` initializes all 3 models with exit code `0` (`v0.4.2`).

### `BUG-003` — Screen did not protect when user stepped away while uncalibrated
- **Severity:** High
- **Found:** Live user test (`v0.4.1`)
- **Root Cause:** `FaceTracker.update()` returned `absence_confirmed=False` and `extra_face_confirmed=False` unconditionally when `calibration.calibrated == False` — blocking unambiguous **0-face (away)** and **2+ face (extra viewer)** protection.
- **Fix:** Updated [face_tracker.py](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/src/airsign/privacy/face_tracker.py) so uncalibrated mode still avoids auto-promoting a single face to `primary_face`, while firing `absence_confirmed` on 0 faces past grace and `extra_face_confirmed` on 2+ faces past persistence.
- **Regression Test:** `tests/unit/test_face_tracker.py::test_uncalibrated_does_not_assume_largest_face_is_primary` (**PASS**). Included in installed `v0.4.2`.

### `BUG-004` — Webcam capture stayed active during Windows session lock (`Win + L`)
- **Severity:** Medium
- **Found:** Phase 5 QA Audit (Scenario 15)
- **Root Cause:** `WTSRegisterSessionNotification` / `WM_WTSSESSION_CHANGE` was not yet wired into `MainWindow` / `AirSignController`.
- **Fix:** Added [session_monitor.py](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/src/airsign/windows/session_monitor.py), `VisionEngine.pause_capture()/resume_capture()`, and `AirSignController.on_os_session_locked()/on_os_session_unlocked()`; registered native event filter in [main_window.py](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/src/airsign/ui/main_window.py).
- **Regression Test:** `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` (**PASS**). *(Pending next EXE rebuild.)*

### `BUG-005` — Live Monitor preview timer not explicitly stopped on taskbar minimize
- **Severity:** Low
- **Found:** Phase 5 QA Audit (Scenarios 13–14)
- **Root Cause:** Qt `hideEvent` is not guaranteed on taskbar minimize across all Windows configurations.
- **Fix:** Added `MainWindow.changeEvent()` invoking `LiveMonitorPage.set_window_minimized(self.isMinimized())`.
- **Regression Test:** `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` (**PASS**). *(Pending next EXE rebuild.)*

### `BUG-006` — Tampered `config.json` accepted out-of-range thresholds/opacity
- **Severity:** Medium (Security / Reliability)
- **Found:** Phase 5 Security Audit
- **Root Cause:** `AppConfig.from_dict()` trusted raw numeric values in `privacy`, `dim`, and `general` sections without bounds clamping.
- **Fix:** Added explicit safe clamping in [config_store.py](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/src/airsign/storage/config_store.py) for thresholds, persistence, recovery hold, auto-lock delay, dim opacity (`0.15–0.95`), and retention days (`0–3650`).
- **Regression Test:** `tests/unit/test_phase5_security_and_camera.py::test_tampered_config_values_safely_clamped` (**PASS**). *(Pending next EXE rebuild.)*

### `BUG-007` — Solid bright/overexposed frame misclassified as `FLAT_SIGNAL`
- **Severity:** Low
- **Found:** Phase 5 Scenario Test `test_s12_lighting_conditions_change_degrades_safely`
- **Root Cause:** In [frame_quality.py](file:///c:/Users/ANURAG%20TIWARI/OneDrive/Desktop/BHAIYA/AirSign/src/airsign/vision/frame_quality.py), `std_lum < flat_std_threshold` ran before `mean_lum > bright_luminance_threshold`, hiding solid overexposed frames.
- **Fix:** Reordered `DARK_OR_COVERED` and `OVEREXPOSED` checks ahead of `FLAT_SIGNAL`.
- **Regression Test:** `test_s12_lighting_conditions_change_degrades_safely` (**PASS**). *(Pending next EXE rebuild.)*

### Additional Non-Bug Operational Fixes Completed Earlier
- `OverlayManager.show()` idempotent fast-path eliminated 10×/sec log spam.
- `discover_cameras(active_index=...)` stopped `Rescan Cameras` from briefly interrupting the live webcam stream.
