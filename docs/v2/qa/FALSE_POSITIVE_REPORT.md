# AirSign 2.0 — False-Positive Report

**Date:** 2026-12-20  
**Test Suite:** `tests/integration/test_v2_qa_scenarios.py::test_false_positive_matrix` & subsystem unit suites

## 1. Executed False-Positive Matrix

| Potential False Trigger | Input Pattern Tested | Expected | Actual Result | Status |
| --- | --- | --- | --- | --- |
| Normal Blinking | 10 blinks (`0.15 s` EAR dip to `0.11`, reopen `0.28`) | 0 eye-closure alerts, 0 away triggers, 10 blinks counted | 0 closures, 0 triggers, `blink_count == 10` | **PASS** |
| Natural Head Movement | Head yaw sway `-12°..+12°`, pitch `+5°` | Remain `LOOKING_AT_SCREEN` | Remained `LOOKING_AT_SCREEN` | **PASS** |
| Background Poster / Tiny Face | Secondary box `0.06×0.08` (<18% primary area) for 10 frames | Filtered out, 0 alerts | `additional_face_confirmed == False`, `0` secondary tracks | **PASS** |
| Brief Hand / Palm Flash | Open palm shown `0.15 s` (< `0.45 s` dwell) then dropped | 0 triggers | `triggered == False` | **PASS** |
| Temporary Secondary Face | 1-frame secondary appearance then exit | 0 escalations | Remained `LEVEL_0_MONITORING` | **PASS** |
| Camera Frame Degraded / Frozen | `DARK_OR_COVERED`, `OVEREXPOSED`, `FROZEN` with spurious face input | Degraded flag, 0 threat escalation | `is_degraded_camera == True`, `LEVEL_0_MONITORING` | **PASS** |
| Correlated Signal Inflation | `looking_away=True` while `primary_face_missing=True`; `observer_score=1.0` with `0` extra faces | No double-counting | Both suppressed (`0` extra points) | **PASS** |

## 2. Known Real-World Edge Cases Requiring Field Tuning

- High-glare eyeglasses under direct backlighting may lower EAR / iris reliability (routed to `UNCERTAIN` when landmarks drop).
- Large TVs or posters positioned closely behind the user (>18% of primary face area) can pass the geometric size filter because BlazeFace detects human-like faces without depth sensing.
- Multi-person live video calls should use **Meeting Mode** or add the conferencing app to **App Guard** (`exclude`).
