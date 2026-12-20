# AirSign — Implementation Checklist

**Document ID:** AIRSIGN-CHK-001  
**Version:** 1.0.0  
**Status:** Ready for Phase 2 Execution (Pending Approval)

---

## Phase 1 — Planning & Sign-Off (Current)
- [x] `PROJECT_REQUIREMENTS.md` completed with acceptance criteria & honest limits
- [x] `SYSTEM_ARCHITECTURE.md` completed with diagrams, threading, FSM & ADRs
- [x] `TECHNICAL_DESIGN.md` completed with CV math, scheduler, risk formula & Win32 details
- [x] `DEVELOPMENT_ROADMAP.md` completed with sequence, dependencies & complexity
- [x] `PROJECT_STRUCTURE.md` completed with clean `src/` layout
- [x] `DATABASE_DESIGN.md` completed with JSON schema & SQLite WAL DDL
- [x] `UI_UX_SPECIFICATION.md` completed with design tokens & 8-page wireframes
- [x] `SECURITY_AND_PRIVACY.md` completed with STRIDE & zero-egress guarantees
- [x] `TESTING_STRATEGY.md` completed with automated & `HW-01`..`HW-14` matrix
- [x] `IMPLEMENTATION_CHECKLIST.md` created
- [ ] Logo direction approved by user (from Phase 1 concept sheet)
- [ ] Planning package approved by user to begin Phase 2 coding

---

## Phase 2 — Scaffolding & Core Contracts
- [ ] Create `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.gitignore`
- [ ] Create `src/airsign/` package tree matching `PROJECT_STRUCTURE.md`
- [ ] Implement `scripts/download_models.py` and download/verify SHA-256 for:
  - [ ] `blaze_face_short_range.task`
  - [ ] `face_landmarker.task`
  - [ ] `hand_landmarker.task`
- [ ] Implement `core/enums.py`, `core/errors.py`, `core/clock.py`, `core/paths.py`
- [ ] Implement `core/config.py` (frozen dataclasses + strict validator)
- [ ] Implement `core/events.py` & `core/interfaces.py`
- [ ] Implement `core/logging_setup.py` (rotating logs + `%USERPROFILE%` redaction)
- [ ] Confirm `ruff`, `mypy`, and initial `pytest` pass

---

## Phase 3 — Pure Privacy Domain & Unit Tests
- [ ] Implement `privacy/face_tracker.py` (primary lock, extra-face size gate, debounce, grace)
- [ ] Implement `privacy/gaze_analyzer.py` (calibration, adaptive EMA, hysteresis, timeout)
- [ ] Implement `privacy/gesture_analyzer.py` (open-palm rules, sensitivity presets, dwell, cooldown)
- [ ] Implement `privacy/app_policy.py` (`always` / `strict` / `excluded` evaluator)
- [ ] Implement `privacy/risk_scorer.py` (weights, attack/release smoothing, overrides)
- [ ] Implement `privacy/fsm.py` (complete transition graph + manual latch invariant)
- [ ] Achieve ≥ 90% test coverage across `airsign/privacy/`

---

## Phase 4 — Persistence Layer
- [ ] Implement `storage/config_store.py` (atomic write, `.bak`, schema migrations)
- [ ] Implement `storage/schema.py` (SQLite WAL PRAGMAs, tables, indexes)
- [ ] Implement `storage/sqlite_repo.py` (batch insert, filters, pagination, retention, rollups, CSV/JSON export with formula-injection escaping)
- [ ] Implement `storage/storage_worker.py` (async bounded batch writer)
- [ ] Pass corruption recovery, retention, and 10k-row query performance tests

---

## Phase 5 — Vision & CPU Pipeline
- [ ] Implement `vision/model_loader.py` (SHA-256 check + `model_asset_buffer` load)
- [ ] Implement `vision/camera_discovery.py` (friendly names on Windows)
- [ ] Implement `vision/camera_source.py` (DSHOW / MSMF fallback, buffer size = 1)
- [ ] Implement `vision/frame_slot.py` (`LatestFrameSlot` + gated `PreviewFrameSlot`)
- [ ] Implement `vision/frame_quality.py` (luminance / flat-signal obstruction check)
- [ ] Implement `vision/pose_math.py` (4×4 matrix decomposition + `solvePnP` fallback)
- [ ] Implement `vision/pipeline.py` (multi-rate scheduler, Eco/Balanced/Performance)
- [ ] Implement `vision/capture_worker.py` (exponential backoff reconnect)
- [ ] Implement `vision/inference_worker.py` (strictly monotonic timestamps)
- [ ] Run `scripts/benchmark_pipeline.py` and verify Balanced CPU ≤ 15% target
- [ ] Verify offline MediaPipe smoke test passes in path with spaces/Unicode

---

## Phase 6 — Windows Integration & Orchestration
- [ ] Implement `windows/single_instance.py` (named mutex + restore signal)
- [ ] Implement `windows/dwm.py` (dark mode, rounded corners, Win11 backdrop fallback, display affinity)
- [ ] Implement `windows/hotkeys.py` (`RegisterHotKey` + `MOD_NOREPEAT` + conflict detection)
- [ ] Implement `windows/session_monitor.py` (`WM_HOTKEY`, `WM_WTSSESSION_CHANGE`, `WM_POWERBROADCAST`)
- [ ] Implement `windows/foreground_app.py` (least-privilege exe basename query)
- [ ] Implement `windows/workstation.py` (`LockWorkStation` + error logging)
- [ ] Implement `windows/startup.py` (`HKCU\...\Run` toggle)
- [ ] Implement `privacy/engine_worker.py`, `protection/executor.py`, `app/bootstrap.py`, `app/self_test.py`
- [ ] Pass 20-cycle deadlock-free ordered shutdown integration test

---

## Phase 7 — MVP (v0.5) Overlays, Tray & Core UI
- [ ] Implement `ui/bridge.py` (`QueuedConnection` marshaling)
- [ ] Implement `ui/theme.py` + `assets/themes/tokens.json` + `dark_glass.qss`
- [ ] Implement `ui/overlays/{overlay_manager,privacy_overlay,dim_overlay}.py` (multi-monitor mixed DPI)
- [ ] Implement `ui/tray.py` (4 icon states, context menu, rate-limited toasts)
- [ ] Implement `ui/main_window.py` (custom title bar + 8-item nav rail)
- [ ] Implement `ui/pages/dashboard_page.py` & `ui/pages/live_monitor_page.py` (with gated preview!)
- [ ] Run early PyInstaller `--onedir` packaging smoke test & live tuning session

---

## Phase 8 — Full Glassmorphism UI (v0.8)
- [ ] Build reusable widgets: `glass_card`, `status_pill`, `risk_gauge`, `toggle_switch`, `hotkey_edit`, `live_canvas`
- [ ] Implement `detection_settings_page.py`
- [ ] Implement `protection_settings_page.py` (response matrix, dim preview, app policy lists)
- [ ] Implement `gesture_hotkey_page.py` (sensitivity presets, live conflict badges)
- [ ] Implement `history_page.py` (filters, pagination, detail drawer, export, clear)
- [ ] Implement `general_settings_page.py`
- [ ] Implement `about_page.py` (model hash badges, licenses, honest limitations)
- [ ] Implement `wizards/onboarding_wizard.py` (4 steps + 3s gaze calibration)
- [ ] Verify DPI scaling at 100%, 125%, 150%, 175%, 200% & keyboard navigation
- [ ] Pass all `pytest-qt` UI tests

---

## Phase 9 — Hardening, Installer & Release (v1.0)
- [ ] Finalize `packaging/airsign.spec`, `packaging/version_info.txt`, `scripts/build_windows.ps1`
- [ ] Run `--self-test` against built `dist/AirSign/AirSign.exe`
- [ ] Complete all manual hardware tests `HW-01` through `HW-14`
- [ ] Confirm 0 outbound network traffic with Windows Firewall audit
- [ ] Confirm 2-hour soak test has flat RSS and 0 crashes
- [ ] Run `pip-audit` on pinned dependencies
- [ ] Integrate approved final AirSign logo (`assets/brand/` → window icon, tray icons, EXE icon, overlay mark)
- [ ] Optional: build Inno Setup installer (`packaging/installer.iss`)
- [ ] Write polished `README.md` with offline setup, limitations, and verification guide
