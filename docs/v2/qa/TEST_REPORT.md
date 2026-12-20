# AirSign 2.0 — Test Report

**Date:** 2026-12-20  
**Environment:** Windows 11 x64 · Python 3.12.1 · pytest 9.2.0 · pytest-cov 7.1.0 · ruff 0.17.8  
**Hardware:** 12 logical / 10 physical CPUs · 15.68 GB RAM · HP Wide Vision HD Camera (`640×480`, `21.3 FPS` probe)

## 1. Execution Summary

| Gate | Command | Result |
| --- | --- | --- |
| Static Lint | `.\.venv\Scripts\python.exe -m ruff check src tests demos scripts launch_airsign_v2.py` | **PASS** — `All checks passed!` |
| Full Automated Suite | `.\.venv\Scripts\python.exe -m pytest --cov=airsign --cov-report=term-missing -v` | **PASS** — **`91 passed in 28.50s`**, **`82%` overall coverage** (10,138 stmts / 1,860 missed) |
| Hardware Benchmark | `.\.venv\Scripts\python.exe scripts\qa_v2_benchmark.py` | **PASS** — exit `0` |
| Live Webcam Probe | `HP Wide Vision HD Camera` via DSHOW | **PASS** — `640×480`, `10/10` frames, `21.3 FPS` |

## 2. Feature & Module Coverage Highlights (AirSign 2.0)

| Subsystem | Module | Coverage | Verified Test Suites |
| --- | --- | --- | --- |
| Attention & Blink | `analysis/attention_analyzer.py` | **85%** | `test_v2_attention_and_blink.py`, `test_v2_qa_scenarios.py` |
| 5-Gesture Engine | `analysis/gesture_recognizer_v2.py` | **95%** | `test_v2_gestures_5.py`, `test_v2_qa_scenarios.py` |
| Environment Health | `vision/frame_quality.py` | **94%** | `test_v2_environment.py`, `test_v2_vision_pipeline.py` |
| Automation Presets | `automation/profiles.py` | **100%** | `test_v2_automation.py` |
| Scheduler & Idle | `automation/scheduler.py` | **89%** | `test_v2_automation.py`, `test_v2_qa_scenarios.py` |
| Orchestrator | `automation/orchestrator.py` | **76%** | `test_v2_protection_integration.py`, `test_v2_qa_scenarios.py` |
| UI Theme / Pages | `ui/v2/theme_v2.py`, `gesture_studio_page.py`, `performance_page.py` | **100%** | `test_v2_ui.py` |
| UI Shell & Core Pages | `main_window_v2.py` (**93%**), `overview_page.py` (**98%**), `privacy_center_page.py` (**97%**), `about_page.py` (**97%**), `detection_engine_page.py` (**96%**), `protection_center_page.py` (**96%**), `settings_page.py` (**96%**), `activity_center_page.py` (**95%**), `privacy_radar_page.py` (**95%**) | **93–98%** | `test_v2_ui.py` |

## 3. Scenario Coverage Matrix

| Scenario | Evidence | Status |
| --- | --- | --- |
| Single user baseline | `test_scenario_single_vs_temp_vs_persistent_secondary_face` | **PASS** (automated) |
| Multiple users & persistent secondary face | `test_scenario_single_vs_temp_vs_persistent_secondary_face`, `test_v2_tracking_and_observer.py` | **PASS** (automated) |
| Temporary secondary face (1-frame blip) | `test_scenario_single_vs_temp_vs_persistent_secondary_face` | **PASS** (automated) |
| User looking away brief vs extended | `test_scenario_looking_away_brief_vs_extended_and_disappearance` | **PASS** (automated) |
| Primary user disappearance | `test_scenario_looking_away_brief_vs_extended_and_disappearance` | **PASS** (automated) |
| Camera obstruction & freeze | `test_v2_environment.py`, `test_scenario_obstruction_disconnect_sleep_resume_and_crash_recovery` | **PASS** (automated) |
| Camera disconnection | `test_v2_risk_engine.py`, `test_v2_protection_integration.py`, `test_phase5_e2e_scenarios.py` | **PASS** (automated) |
| Hand gestures (all 5) | `test_v2_gestures_5.py` | **PASS** (automated) |
| Calibration & numeric JSON persistence | `test_v2_vision_pipeline.py`, `test_calibration.py` | **PASS** (automated) |
| Overlay, dimming, countdown, OS lock gate | `test_v2_protection_integration.py` | **PASS** (automated) |
| App Guard CRUD & sensitivity | `test_v2_app_guard.py`, `test_v2_ui.py` | **PASS** (automated) |
| Automation modes, schedule, idle, restart | `test_v2_automation.py`, `test_v2_ui.py` | **PASS** (automated) |
| All 13 UI views, tray & Quick Shield | `test_v2_ui.py` + offscreen visual QA | **PASS** (automated) |
| Physical dual-monitor hot-unplug, real glasses glare, hardware S3 sleep/wake | Not executed in headless CI | **MANUAL CHECK PENDING** |
