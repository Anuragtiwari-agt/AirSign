# AirSign 2.0 — Testing & Quality Assurance Strategy

**Document ID:** AS2-TST-001  
**Version:** 2.0.0-draft  
**Inherited Baseline:** `51/51` passing tests, `78%` statement coverage (`v1.0.0`)

---

## 1. Test Pyramid & Coverage Targets

| Layer | Share | Target Coverage | Tools |
| --- | --- | --- | --- |
| **Unit Tests** (`core`, `tracking`, `analysis`, `policy`, `risk`, `storage`, `telemetry`) | ~65% | **`≥ 90%`** on `risk`/`tracking`/`analysis`; `≥ 92%` on `storage` | `pytest`, `FakeClock`, synthetic landmark fixtures |
| **Integration Tests** (worker backpressure, `v1→v2` DB migration, Privacy Self-Audit, Hotkeys, WTS lock) | ~20% | **`≥ 80%`** | `pytest`, temp dirs, fake `CameraSource`/`OsLockPort` |
| **UI Tests** (all 13 pages, Quick Shield, Privacy Radar, Recovery Countdown, Performance charts) | ~15% | **`≥ 80%`** | `pytest` offscreen Qt / `pytest-qt` |
| **Manual Hardware & Release Validation** | Release gate | 100% pass on checklist | Physical Windows 11 laptop + dual monitor |

---

## 2. New `v2.0` Test Suites Required
1. **`test_face_entry_exit.py`:** Persistent track IDs, `FaceEntered`/`FaceExited` durations, multi-observer simultaneous tracking, uncalibrated 0/2+ safety.
2. **`test_blink_and_closure.py`:** Blink pulse counting (blinks/min), sustained eye closure vs natural blink grace, glasses/occlusion fallback to `UNCERTAIN`.
3. **`test_five_gestures.py`:** Positive & negative fixtures for **Open Palm**, **Two Fingers**, **Thumbs Up** (blocked when additional face present!), **Closed Fist**, and **Hand Wave** (3 reversals in `1.2 s`), plus cooldown & release-to-rearm.
4. **`test_risk_engine_v2.py`:** Confidence weighting, temporal accumulation/decay, threat tiers (`NONE`→`CRITICAL`), contributor explainability, `DEGRADED_SECURITY`, `LOCKED`, `RECOVERY_PENDING` countdown abort on returning threat.
5. **`test_automation_and_policy.py`:** All 5 modes + Custom profiles CRUD, `IdleDetector`, `Scheduled Monitoring` edge times (midnight wrap!), `External Display` hot-plug switch, `App Guard` precedence.
6. **`test_sqlite_v2_migration.py`:** Migrates real `v1.0.0` `airsign.db` to `v2` preserving 100% of rows; verifies `face_visits`, `daily_rollups`, `perf_samples`, retention pruning, and CSV formula escaping.
7. **`test_privacy_auditor.py`:** Clean dir → `PASS`; stray `.jpg` → `WARN`; corrupt `.task` → `FAIL`; DPAPI Re-ID off-by-default & purge on opt-out.
8. **`test_ui_13_pages.py`:** Navigates all 13 pages, switches modes, toggles Quick Shield, tests minimize/restore, verifies zero Qt warnings and zero blocking calls.
9. **`test_import_boundaries.py`:** AST test enforcing the acyclic module dependency map (zero forbidden imports in `core`, `tracking`, `analysis`, `policy`, `risk`).

---

## 3. Mandatory Manual Hardware Gate (Before `v2.0.0` Tag)
- `MH-01`: Real dual-monitor mixed-DPI (`150%` + `100%`) overlay + unplug mid-shield.
- `MH-02`: Live `Win + L` lock/unlock confirming webcam LED turns **OFF** while locked.
- `MH-03`: Live Zoom/Teams meeting auto-switch (`Meeting Mode`) and camera recovery afterward.
- `MH-04`: Live 2-hour continuous webcam soak test (`RSS` drift `≤ 15 MB`, `0` crashes).
- `MH-05`: Clean Windows 10/11 VM install of `AirSign-Setup-2.0.0.exe` → `--self-test` → launch → Firewall block check → uninstall (both keep-config & wipe-data paths).
- `MH-06`: Real-world 1-hour solo work false-positive check (`0` unintended overlays/locks).
