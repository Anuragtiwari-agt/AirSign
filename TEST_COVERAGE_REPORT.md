# AirSign — Test Coverage Report

**Document ID:** AIRSIGN-QA-COV-001  
**Date:** 2026-12-20  
**Command:** `.\.venv\Scripts\python.exe -m pytest --cov=airsign --cov-report=term -v`  
**Result:** **51 passed in 7.60 s · Total Statement Coverage: 78%** (`4,646 / 5,941` statements covered)

---

## 1. Coverage by Architectural Layer

| Layer | Key Modules | Coverage | Notes |
| --- | --- | --- | --- |
| **`airsign.core`** | `enums`, `errors`, `events`, `interfaces`, `protection_types` (`100%`), `config` (`96%`) | **High (~92%)** | `logging_setup.py` (`0%`) is pure handler wiring; safe candidate for future unit test |
| **`airsign.privacy`** | `privacy_engine` (`91%`), `gesture_analyzer` (`92%`), `gaze_analyzer` (`89%`), `calibration` (`88%`), `face_tracker` (`85%`) | **Very High (~89%)** | All critical risk/FSM/tracking logic deeply covered |
| **`airsign.storage`** | `config_store` (`97%`), `sqlite_repo` (`96%`) | **Very High (~97%)** | Atomic backup, tampering bounds, SQLi & CSV escape verified |
| **`airsign.protection`** | `overlay_manager` (`89%`), `screen_controller` (`79%`), `window_controller` (`77%`), `lock_controller` (`75%`), `action_manager` (`73%`) | **High (~81%)** | Remaining uncovered lines are real `win32` `ctypes` calls & rare error-log paths |
| **`airsign.ui`** | `theme` (`98%`), `about` (`94%`), `detection` (`94%`), `overview` (`93%`), `activity` (`92%`), `protection` (`92%`), `settings` (`91%`), `gestures` (`89%`), `tray` (`84%`), `main_window` (`83%`), `live_monitor` (`76%`), `widgets` (`57%`) | **High (~84%)** | Uncovered lines in `widgets.py` are `QPainter.paintEvent` & interactive key-press branches |
| **`airsign.vision`** | `frame_slot` (`91%`), `frame_quality` (`88%`), `capture_worker` (`83%`), `model_loader` (`81%`), `pipeline` (`72%`), `pose_math` (`66%`), `engine` (`31%`), `inference_worker` (`27%`), `camera_source` (`25%`), `camera_discovery` (`17%`), `overlay_draw` (`18%`) | **Moderate (~56%)** | Lower coverage on real DirectShow hardware adapters & OpenCV drawing helpers (tested via live demos & smoke test) |
| **`airsign.windows`** | `dwm` (`84%`), `session_monitor` (`57%`), `hotkeys` (`48%`), `startup` (`22%`) | **Moderate (~49%)** | OS-specific `winreg` / Win32 message-loop branches verified via live Windows smoke tests |
| **`airsign.app`** | `controller` (`72%`), `__main__` (`0%`) | **Good (~65%)** | `__main__.py` verified via frozen `AirSign.exe --self-test` & live launch |

---

## 2. Exact Per-File Coverage Summary

```text
TOTAL: 5941 statements, 1295 missed, 78% covered (51 passed in 7.60s)
```

*(Full per-file table produced by `pytest --cov=airsign --cov-report=term`.)*

---

## 3. Recommended Next Coverage Additions (Optional Post-v1.0)
1. Add unit test for `airsign/vision/inference_worker.py` with a fake pipeline double to verify sequence-gap frame skipping.
2. Add mocked `winreg` test for `airsign/windows/startup.py`.
3. Add `qtbot` widget interaction tests covering `HotkeyCaptureEdit` and `ToggleSwitch` mouse/keyboard events.
4. Add unit test for `airsign/core/logging_setup.py` verifying `<USER_HOME>` path redaction.
