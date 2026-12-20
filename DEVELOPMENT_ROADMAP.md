# AirSign — Development Roadmap & Implementation Sequence

**Document ID:** AIRSIGN-ROAD-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Milestone Strategy

Development is structured into **7 incremental phases** with early packaging/risk validation (MediaPipe CPU + Windows PyInstaller bundle tested early rather than deferred to the end).

| Milestone | Scope | Exit Gate |
| --- | --- | --- |
| **M0 — Phase 1 (Current)** | Architecture, specs, database/UI/security design, logo concepts | User approval of docs + logo direction |
| **M1 — Foundation & Domain Core** | Project scaffolding, `core/`, `storage/`, `privacy/` (zero UI/hardware) | 100% deterministic unit tests green (`≥ 90%` coverage on `privacy/`) |
| **M2 — Vision & CPU Pipeline** | Camera capture, MediaPipe CPU buffer loading, multi-rate scheduler, benchmark script | Live webcam + offline models running smoothly ≤ 15% CPU in Balanced mode |
| **M3 — MVP Functional Shield (v0.5)** | Windows integration (`hotkeys`, `LockWorkStation`, `WTS`), multi-monitor overlays/dimmer, System Tray, minimal Dashboard + Live Monitor | End-to-end shoulder-surf → overlay & palm → lock working reliably |
| **M4 — Full Glassmorphism UI (v0.8)** | All 8 polished pages, reusable glass widgets, Activity History pagination/export, Onboarding Wizard, Calibration | `pytest-qt` green; clean DPI scaling 100%–200% |
| **M5 — Hardening & Packaging (v1.0)** | PyInstaller `--onedir`, `--self-test`, Inno Setup script, soak tests, firewall audit, documentation | All `HW-01`..`HW-14` acceptance checks pass |
| **M6 — Post-v1.0 Enhancements** | Secondary unlock gesture, adaptive AC/battery power switching, code-signing, optional iris toggle tuning | User feedback & telemetry-free field testing |

---

## 2. Detailed Implementation Sequence, Dependencies & Complexity

Complexity scale: **S** (Small, < 0.5 day), **M** (Medium, 0.5–1.5 days), **L** (Large, 2–3 days), **XL** (Extra Large, 3–5 days).

```mermaid
flowchart LR
    S1["1. Scaffolding & Tooling\n(S)"] --> S2["2. Core DTOs & Config\n(M)"]
    S2 --> S3["3. Privacy Domain Logic\n(L)"]
    S2 --> S4["4. Storage Layer\n(M)"]
    S2 --> S5["5. Vision & MediaPipe CPU\n(L)"]
    S2 --> S6["6. Windows Integration\n(L)"]
    S3 --> S7["7. Engine & Bootstrap\n(M)"]
    S4 --> S7
    S5 --> S7
    S6 --> S7
    S7 --> S8["8. Overlays, Tray & MVP UI\n(L)"]
    S8 --> S9["9. Full 8-Page Glass UI\n(XL)"]
    S9 --> S10["10. Packaging & Hardening\n(L)"]
```

| Order | Step | Modules / Files | Depends On | Complexity | Deliverable / Verification |
| --- | --- | --- | --- | --- | --- |
| **1** | **Project Scaffolding & Tooling** | `pyproject.toml`, `requirements*.txt`, `.gitignore`, `src/airsign/` skeleton, `scripts/download_models.py`, `assets/models/checksums.json` | M0 approval | **S** | Editable install works; `ruff`, `pytest`, `mypy` run cleanly; `.task` models verified offline |
| **2** | **Core Contracts & Config Schema** | `airsign/core/{enums,config,events,interfaces,paths,clock,errors,logging_setup}.py` | 1 | **M** | Strict dataclasses, bounds validation, `_MEIPASS` + `%LOCALAPPDATA%` resolvers, redacted logger |
| **3** | **Pure Privacy Domain Engine** | `airsign/privacy/{face_tracker,gaze_analyzer,gesture_analyzer,app_policy,risk_scorer,fsm}.py` | 2 | **L** | Unit tests with `FakeClock` & synthetic landmarks passing at ≥ 90% coverage |
| **4** | **Local Persistence Layer** | `airsign/storage/{config_store,schema,sqlite_repo,storage_worker}.py` | 2 | **M** | Atomic JSON config + `.bak` recovery; SQLite WAL schema, indexes, retention, CSV escape tests |
| **5** | **Vision & MediaPipe CPU Pipeline** | `airsign/vision/{camera_discovery,camera_source,frame_slot,frame_quality,model_loader,pose_math,pipeline,capture_worker,inference_worker}.py`, `scripts/benchmark_pipeline.py` | 2 | **L** | `model_asset_buffer` offline loading verified; multi-rate scheduler benchmarked on CPU |
| **6** | **Windows OS Integration** | `airsign/windows/{single_instance,dwm,hotkeys,session_monitor,foreground_app,workstation,startup}.py` | 2 | **L** | Hotkeys, `WTS_SESSION_LOCK`, `LockWorkStation`, DWM dark/corners, foreground exe name verified |
| **7** | **Composition Root & Orchestrator** | `airsign/privacy/engine_worker.py`, `airsign/protection/executor.py`, `airsign/app/{bootstrap,self_test}.py` | 3, 4, 5, 6 | **M** | Headless end-to-end run + deadlock-free ordered shutdown test (20 cycles) |
| **8** | **MVP Overlays, Tray & Core UI** | `airsign/ui/{bridge,theme,main_window,tray}.py`, `overlays/*`, minimal `dashboard_page`, `live_monitor_page` | 7 | **L** | **MVP v0.5:** Multi-monitor overlay, dimming, tray menu, live preview gating, quick actions |
| **9** | **Full 8-Page Glassmorphism UI & Wizard** | `widgets/*`, remaining 6 settings/history/about pages, `onboarding_wizard.py`, `assets/themes/*` | 8 | **XL** | **v0.8:** Full design token polish, animations, 3s calibration, History pagination/export |
| **10** | **PyInstaller Packaging, Soak & QA** | `packaging/{airsign.spec,version_info.txt,installer.iss}`, `scripts/build_windows.ps1` | 9 | **L** | **v1.0:** Clean `--onedir` build passing `--self-test` & `HW-01`..`HW-14` |

---

## 3. High-Risk Validation Checkpoints (Fail-Fast Gates)

1. **After Step 5 (Early Vision Check):** Run `scripts/benchmark_pipeline.py` on target laptop hardware *before* building full UI. If `FaceLandmarker` or `HandLandmarker` exceeds CPU budget, tune ROI cropping, frame size (`480×360`), or default cadence immediately.
2. **After Step 5 (Non-ASCII Path Check):** Test loading `.task` models via `model_asset_buffer` from a temporary directory containing spaces and Unicode characters.
3. **After Step 8 (Early Multi-Monitor & Packaging Probe):** Run a quick prototype PyInstaller `--onedir` build at MVP (v0.5) rather than waiting until v1.0, catching missing MediaPipe DLLs / protobuf hidden imports early.
4. **After Step 8 (False-Positive Tuning Session):** Use AirSign live for 1–2 real work hours on your own laptop to tune default `yaw/pitch`, `gaze_timeout_s`, `dwell_time_s`, and `extra_face_relative_area` before locking defaults.

---

## 4. Estimated Total Effort

- **Steps 1–8 (Functional MVP v0.5):** ~9–12 focused engineering days.
- **Step 9 (Complete Polished Glassmorphism UI v0.8):** ~5–7 focused engineering days.
- **Step 10 (Hardening, Packaging & QA v1.0):** ~3–4 focused engineering days.
- **Total to Production v1.0:** ~17–23 focused engineering days (solo senior engineer pace).
