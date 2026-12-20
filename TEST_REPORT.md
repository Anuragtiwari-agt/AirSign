# AirSign — Phase 5 Integration & QA Test Report

**Document ID:** AIRSIGN-QA-TEST-001  
**Date:** 2026-12-20  
**Tested Source Version:** `0.4.2` + Phase 5 QA fixes (`BUG-004`–`BUG-007`)  
**Installed Binary Audited:** `%LOCALAPPDATA%\Programs\AirSign\AirSign.exe` (`v0.4.2`, pending rebuild for `BUG-004`–`BUG-007`)  
**Environment:** Windows 11 (`10.0.26300`), Python `3.12.1`, 12 logical / 10 physical CPUs, 15.7 GB RAM, `HP Wide Vision HD Camera`

---

## 1. Executive Summary

| Suite / Gate | Executed | Passed | Failed | Result |
| --- | --- | --- | --- | --- |
| Automated Unit Tests (`tests/unit/`) | 34 | 34 | 0 | **PASS** |
| Automated Integration & Scenario Tests (`tests/integration/`) | 17 | 17 | 0 | **PASS** |
| **Total `pytest` Suite** | **51** | **51** | **0** | **PASS (7.60 s)** |
| Static Lint (`ruff check src tests demos scripts`) | All files | 0 errors | 0 | **PASS** |
| Frozen `AirSign.exe --self-test` (`v0.4.2`) | 1 | 1 | 0 | **PASS (exit 0, 3.59 s)** |
| Real Webcam Smoke Test (`HP Wide Vision HD Camera`) | 1 | 1 | 0 | **PASS (`640×480 @ 15 fps`)** |

---

## 2. Unit Testing Matrix

| Area | Test File | Tests | Status |
| --- | --- | --- | --- |
| Configuration validation, presets & atomic JSON | `tests/unit/test_config.py` | 3 | PASS |
| Face tracking (calibrated & uncalibrated away/multi-face) | `tests/unit/test_face_tracker.py` | 4 | PASS |
| Head-pose Euler math, EAR & iris ratios | `tests/unit/test_pose_math.py` | 3 | PASS |
| Gaze classification (all 7 states, hysteresis, blink grace) | `tests/unit/test_gaze_analyzer.py` | 4 | PASS |
| Open-palm gesture recognition, dwell & cooldown | `tests/unit/test_gesture_analyzer.py` | 2 | PASS |
| Calibration workflow (0/2+ faces, lighting, sway) | `tests/unit/test_calibration.py` | 2 | PASS |
| Privacy risk scoring, 7-state FSM, manual latch, anti-loop | `tests/unit/test_privacy_engine.py` | 5 | PASS |
| Protection controllers (`Lock`, `Window`, `Action`, hotkeys) | `tests/unit/test_protection_controllers.py` | 4 | PASS |
| Persistent storage (`ConfigStore` `.bak` recovery, SQLite, CSV escape) | `tests/unit/test_storage.py` | 2 | PASS |
| Security, bounds clamping, SHA-256 tamper & SQLi | `tests/unit/test_phase5_security_and_camera.py` | 5 | PASS |

---

## 3. Scenario-Based E2E Test Matrix (Scenarios 1–18)

All 18 requested scenarios were executed in `tests/integration/test_phase5_e2e_scenarios.py` (`pytest` offscreen Qt + full domain stack) and hardware smoke tests where applicable:

| # | Scenario | Automated Test | Result | Notes |
| --- | --- | --- | --- | --- |
| 1 | Only primary user visible | `test_s01_only_primary_user_visible` | **PASS** | Stays `MONITORING`, `action=NONE` |
| 2 | Second person enters camera view | `test_s02_second_person_enters_view` | **PASS** | Escalates to `PROTECTION_ACTIVE` (`OVERLAY`, `EXTRA_FACE`) |
| 3 | Second face appears briefly | `test_s03_second_face_appears_briefly_no_false_trigger` | **PASS** | Filtered by persistence debounce; stays `MONITORING` |
| 4 | Primary user temporarily disappears | `test_s04_primary_user_temporarily_disappears_grace_then_protect` | **PASS** | `GRACE` during 0.5 s; `PROTECTION_ACTIVE` after >1.0 s |
| 5 | Primary user looks left | `test_s05_s06_s07_s08_gaze_away_and_return[LOOKING_LEFT]` | **PASS** | Classifies `LOOKING_LEFT` → `SUSPICIOUS` (`DIM`) |
| 6 | Primary user looks right | `test_s05_s06_s07_s08_gaze_away_and_return[LOOKING_RIGHT]` | **PASS** | Classifies `LOOKING_RIGHT` → `SUSPICIOUS` (`DIM`) |
| 7 | Primary user looks down | `test_s05_s06_s07_s08_gaze_away_and_return[LOOKING_DOWN]` | **PASS** | Classifies `LOOKING_DOWN` → `SUSPICIOUS` (`DIM`) |
| 8 | Primary user returns to screen | `test_s05_s06_s07_s08_gaze_away_and_return` | **PASS** | Returns cleanly to `LOOKING_AT_SCREEN` / `MONITORING` |
| 9 | Palm gesture activates protection | `test_s09_palm_gesture_activates_protection` | **PASS** | Triggers `OverlayManager.is_visible == True` |
| 10 | Camera disconnects mid-stream | `test_s10_s11_camera_disconnect_and_unavailable` | **PASS** | Releases handle, enters `RECONNECTING` |
| 11 | Webcam unavailable | `test_s10_s11_camera_disconnect_and_unavailable` | **PASS** | Backoff retry loop, never crashes |
| 12 | Lighting conditions change | `test_s12_lighting_conditions_change_degrades_safely` | **PASS** | Caught & fixed `BUG-007` (`OVEREXPOSED` vs `FLAT_SIGNAL`) |
| 13 | Application minimized | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Caught & fixed `BUG-005`; stops preview timer on minimize |
| 14 | Application restored | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Restores cleanly |
| 15 | Windows locks / unlocks | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Caught & fixed `BUG-004` (`WTSRegisterSessionNotification`) |
| 16 | Multiple monitors connected | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Creates 1 overlay window per `QScreen` *(manual dual-monitor DPI visual test still recommended)* |
| 17 | Protection activates & recovers | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Hotkey panic → `PROTECTION_ACTIVE` → recovery → `MONITORING` |
| 18 | Force-close / shutdown | `test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray` | **PASS** | Zero lingering overlays; user-mode OS HWND teardown ensures never trapped |

---

## 4. False Positive / False Negative Qualitative Evaluation & Limitations

| Condition | Expected Behavior | Honest Limitation / Field Note |
| --- | --- | --- |
| Multiple people in background | Filtered if area `< 18%` of primary face (`extra_face_relative_area`) and height `< 6%` | Very close passers-by or large TV portraits can still trigger `EXTRA_FACE` |
| Poor / dark lighting | `FrameQuality.DARK_OR_COVERED` transitions gaze to `UNCERTAIN` | BlazeFace recall drops sharply below ~25 luminance |
| Glasses & facial occlusion | Head pose (`FaceLandmarker` 478 mesh) stays stable with clear frames | Heavy glare/thick frames degrade optional iris refinement; head pose remains dependable |
| Temporary eye movements / blinks | `ear_blink_grace_s=0.45 s` suppresses blink false positives | Rapid side-eye glances without head turn are not reliably detectable on 480p webcams |
| Natural head movement | Adaptive EMA + `5°` hysteresis + `3.0 s` away timeout | Rapid posture slouching may require recalibration |
| Different seating positions / camera angles | Trimmed-median baseline calibration compensates off-center webcams | Moving chair far outside `max_center_distance=0.35` after calibration triggers loss; click **Recalibrate** |

---

## 5. Manual Hardware Tests Still Recommended Before `v1.0.0` Public Release
- Live **dual-monitor mixed-DPI** visual check (`150%` laptop + `100%` external monitor).
- 2-hour continuous real-webcam soak test monitoring RSS stability and thermal behavior.
- Real `Win + L` manual test on the rebuilt binary containing `BUG-004` (`session_monitor.py`).

---

## 6. Release-Readiness Assessment

**Status: CONDITIONAL GO (Release Candidate — rebuild required before installing `v0.5.0`)**  
- **Zero critical/blocker defects remain** in source code (`51/51` tests pass, `ruff` clean, zero outbound network traffic, zero saved frames).
- **Required before tagging `v1.0.0`:**
  1. Rebuild & reinstall `AirSign.exe` to ship the 4 Phase 5 fixes (`BUG-004`–`BUG-007`) currently only in source.
  2. Complete the 3 manual hardware verification items above (dual-monitor mixed DPI, live `Win + L`, 2-hour soak).
  3. Address optional RAM optimization (`383.9 MB` live RSS vs `350 MB` aspirational target).
