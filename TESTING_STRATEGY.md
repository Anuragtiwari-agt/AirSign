# AirSign — Testing & Quality Assurance Strategy

**Document ID:** AIRSIGN-QA-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Testing Pyramid & Principles

Because real webcams, Win32 global hotkeys, and multi-monitor setups are flaky inside CI runners, AirSign uses a **4-tier test strategy**:

1. **Unit Tests (Fast, Deterministic, ~70% of suite):** Pure Python tests covering `airsign.core`, `airsign.privacy`, `airsign.storage`, and geometry/math helpers in `airsign.vision` using an injectable fake clock (`FakeClock`) and synthetic detection/landmark fixtures.
2. **Integration Tests (~20%):** Component wiring across `CaptureWorker` (fake `CameraSource`), `InferenceWorker` (prerecorded fixtures or real MediaPipe smoke test), `Engine`, `StorageWorker` (temp SQLite DB), and `ConfigManager` (temp dir).
3. **UI / Qt Tests (~10%):** `pytest-qt` (`qtbot`) headless tests verifying page navigation, settings validation, live signal marshaling, overlay show/hide/multi-screen logic, and tray menu actions.
4. **Hardware / Windows Manual & Packaging Verification:** Structured acceptance test script run on physical Windows 11 hardware (webcam, dual monitors, Teams/Zoom contention, Sleep/Resume, PyInstaller `onedir` executable).

---

## 2. Unit Test Matrix

| Module | Test Scenarios | Key Assertions |
| --- | --- | --- |
| `core/config` | Valid load, missing keys merge defaults, out-of-range clamp, corrupt JSON fallback to `.bak`, double-corrupt fallback to defaults, schema migration | Zero exceptions; atomic write leaves no `.tmp` files; bounds enforced |
| `privacy/face_tracker` | Initial largest-centered selection, bystander passing behind (no swap), extra face size gate (ignore tiny poster), persistence debounce (2 frames ≠ confirm, 3 frames = confirm), grace timeout loss & recovery, recalibrate reset | Exact track ID stability & transition timing |
| `privacy/gaze_analyzer` | Synthetic rotation matrices (`0°`, `±30° yaw`, `±25° pitch`), calibration offset subtraction, EMA smoothing, hysteresis (no oscillation at `27.9°/28.1°`), `away_duration_s` accumulation & reset, `UNKNOWN` does not advance gaze timer | Angles accurate within `±1°`; no single-frame flips |
| `privacy/gesture_analyzer` | Upright open palm fixture passes, closed fist fails, waving sideways fails, tiny distant hand fails, pointing index fails, dwell progress ramp, 1-frame dropout tolerance, cooldown blocks repeat trigger, edge-trigger requires release | Zero false triggers across negative landmark fixtures |
| `privacy/risk_scorer` | Signal weights sum & cap at 100, fast attack vs slow decay, `m_app = 0.0` (excluded) vs `1.25` (strict), instant bypass flags | Exact numerical bounds `[0, 100]` |
| `privacy/fsm` | Full legal transition graph, instant hotkey latch never auto-restores, `min_hold_s` blocks premature restore, `clear_hold_s` resets on flicker threat, `LOCKING → LOCKED` pauses camera, `EXCLUDED_APP` ignores visual threats while allowing manual hotkey | 100% transition coverage; zero illegal states |
| `storage/sqlite_repo` | Batch insert, query filters (type, severity, date, search), pagination, SQLi string safety, retention pruning, row cap trim, clear history, CSV export formula-injection escaping | Sub-10 ms queries on 10,000 seeded rows |
| `vision/paths & integrity` | Frozen vs source path resolution, SHA-256 mismatch detection | Rejects tampered model safely |

---

## 3. Integration & Concurrency Tests

1. **Bounded Frame Drop Test:** Inject 60 fps synthetic frames while `InferenceWorker` sleeps 100 ms/frame. Verify `LatestFrameSlot` memory stays constant and processed frames are always the *newest* sequence numbers.
2. **Deadlock-Free Shutdown Test:** Start all 4 workers (`Capture`, `Inference`, `Engine`, `Storage`) under active load, issue `stop()` repeatedly across 20 cycles. Every cycle terminates cleanly within ≤ 2.0 s with zero lingering daemon threads.
3. **Config Hot-Reload Test:** Mutate thresholds & power profile while engine is running; verify updated rules take effect on the very next tick without dropping state or restarting workers.
4. **Camera Disconnect / Reconnect Simulation:** Fake `CameraSource` returns `False` for 10 calls then recovers. Verify exponential backoff, `RECONNECTING` status emission, toast trigger after 3 cycles, and automatic return to `MONITORING`.
5. **MediaPipe Model Smoke Test (Real CPU Models, Offline):** Run `FaceDetector`, `FaceLandmarker`, and `HandLandmarker` via `model_asset_buffer` against small synthetic/test fixture images containing zero faces, one face, and non-ASCII Windows folder path copy! Verify clean load & execution under `Delegate.CPU`.

---

## 4. UI & Protection Overlay Tests (`pytest-qt`)

- Main window instantiates cleanly without unhandled Qt warnings; all 8 sidebar routes load and switch.
- Leaving `Live Monitor` sets `preview_enabled == False` immediately (verifies CPU-saving gating).
- Triggering `ProtectionCommand(OVERLAY)` shows one overlay per screen reported by `QGuiApplication.screens()`.
- Manual latch overlay does not close when receiving safe `StateSnapshot(MONITORING)` events.
- Invalid hotkey string displays inline validation error and prevents saving bad binding.
- Activity History table displays 100 rows/page from a 5,000-row temp DB without freezing Qt event loop.

---

## 5. Manual Hardware Acceptance Matrix (Windows 11)

Execute prior to **MVP (v0.5)** and **v1.0** release tags:

| ID | Test Case | Pass Criteria |
| --- | --- | --- |
| `HW-01` | Normal solo use (15 min coding/reading) | 0 unintended overlays/locks; Balanced CPU ≤ 15% avg |
| `HW-02` | Second person walks behind user and pauses | Red alert + overlay within ≤ 1 s of dwell confirmation |
| `HW-03` | User steps away from desk | Grace indicator during 1.5 s; dim/overlay activates cleanly after |
| `HW-04` | Natural glance / blink / sip of water (< 2 s) | Does NOT trigger gaze protection |
| `HW-05` | Sustained head turn left/right/down (> 3.5 s) | Gaze dim/overlay triggers reliably |
| `HW-06` | Open-palm stop gesture held 0.5 s | Triggers instant configured action; casual typing/scratching does NOT |
| `HW-07` | Multi-monitor mixed DPI (e.g. 150% laptop + 100% external) | Overlay covers 100% of BOTH screens with zero gaps or taskbar leak |
| `HW-08` | Webcam privacy shutter closed / dark room | Flags `DARK_OR_COVERED` accurately |
| `HW-09` | Open Zoom / Teams while AirSign running | Graceful camera-busy notice or auto-pause when excluded; recovers after call |
| `HW-10` | `Win + L` lock & unlock / Laptop Sleep & Wake | Camera LED turns OFF while locked/sleeping; resumes smoothly on unlock |
| `HW-11` | Global hotkeys while VS Code / Browser focused | All 4 hotkeys execute within ≤ 100 ms |
| `HW-12` | Outbound firewall block (`AirSign.exe`) | 100% functionality preserved; 0 outbound sockets |
| `HW-13` | PyInstaller `--onedir` launch from `C:\Program Files\AirSign\` (with non-ASCII Windows username test!) | Starts ≤ 3.5 s, models load from buffer, writes data only to `%LOCALAPPDATA%\AirSign\` |
| `HW-14` | 2-hour continuous soak test | RSS delta ≤ 15 MB (no memory leak), 0 crashes |

---

## 6. Performance Benchmarking Harness

A standalone dev script `scripts/benchmark_pipeline.py` measures:
- Per-model median / p95 inference latency (ms) on CPU: `FaceDetector`, `FaceLandmarker`, `HandLandmarker`.
- Full loop throughput (effective Hz) across `Eco`, `Balanced`, and `Performance` profiles.
- Process CPU% and RSS memory sampled every 2 s via `psutil`.
- Output printed as markdown table for release sign-off notes.

---

## 7. CI / Quality Gate Targets

- **Lint & Type Check:** `ruff check .` (zero errors), `mypy airsign/core airsign/privacy airsign/storage` (strict clean).
- **Automated Test Coverage:**
  - `airsign/privacy`: **≥ 90%** branch/line coverage
  - `airsign/core` & `airsign/storage`: **≥ 85%** coverage
  - Overall repo target: **≥ 75%** coverage
- **Build Gate:** Clean PyInstaller `--onedir` build + headless `--self-test` flag exit code `0` (verifies bundled imports, `.task` SHA-256 checksums, and MediaPipe CPU init without requiring a live webcam).
