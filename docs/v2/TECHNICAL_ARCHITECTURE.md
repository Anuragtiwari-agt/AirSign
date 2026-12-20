# AirSign 2.0 — Technical Architecture & Pinned Dependencies

**Document ID:** AS2-TEC-001  
**Version:** 2.0.0-draft

---

## 1. Verified Pinned Technology Stack (Windows x64)

Exact baseline versions verified working together on Python `3.12.1` (compatible with `3.11+` / `<3.13`):

| Package | Pinned Version | Status in `v1.0.0` | Role in `v2.0` |
| --- | --- | --- | --- |
| **Python** | `3.12.1` (`>=3.11,<3.13`) | Verified | Runtime |
| **`mediapipe`** | `0.10.35` | Verified | Tasks API (`FaceDetector`, `FaceLandmarker`, `HandLandmarker`, CPU delegate) |
| **`opencv-contrib-python`** | `5.1.0.95` | Verified | Single authoritative `cv2` binary (do **not** co-install `opencv-python-headless` — removes shared namespace files!) |
| **`numpy`** | `2.1.3` | Verified | Matrix math, Euler decomposition, thumbnail stats |
| **`PySide6-Essentials`** | `6.12.1` | Verified | Desktop UI, multi-monitor overlays, Quick Shield, QPainter charts |
| **`pywin32`** | `>=308,<312` *(add in M1)* | **To Add & Pin** | DPAPI (`win32crypt`), `win32gui`/`win32con` helpers (paired with `ctypes` for `WTS`/`RegisterHotKey`/`LockWorkStation`) |
| **`psutil`** | `7.2.2` | Verified | CPU%, RSS RAM, `net_connections()` for Privacy Center self-audit |
| **`pytest`** | `9.2.0` | Verified | Unit, integration & scenario test runner |
| **`pytest-cov`** | `7.1.0` | Verified | Coverage enforcement |
| **`ruff`** | `0.17.8` | Verified | Fast lint & style verification |
| **`pyinstaller`** | `6.22.3` | Verified | `--onedir` bundling with `collect_all("mediapipe")` |
| **Inno Setup** | `6.7.3` | Verified | Per-user Windows installer (`ISCC.exe`) |

> **PyInstaller Packaging Note (from `v1.0.0` `BUG-001` & `BUG-002`):** Never exclude `matplotlib` (imported by MediaPipe's `drawing_utils`) and always use `collect_all("mediapipe")` so `mediapipe.tasks.c` and native DLLs bundle cleanly.

---

## 2. Verified Offline Model Assets (`assets/models/`)

All models loaded exclusively via `Path.read_bytes()` → `BaseOptions(model_asset_buffer=data, delegate=Delegate.CPU)` to bypass Windows space/Unicode path bugs:

| File | Size | SHA-256 Digest | Task API |
| --- | --- | --- | --- |
| `blaze_face_short_range.tflite` | `229,746 B` | `b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f` | `FaceDetector` |
| `face_landmarker.task` | `3,758,596 B` | `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff` | `FaceLandmarker` |
| `hand_landmarker.task` | `7,819,105 B` | `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` | `HandLandmarker` |

*(Optional P2 Re-ID model is intentionally NOT bundled until legal/UX review approves a compact CPU model.)*

---

## 3. Target Source Package Structure (`src/airsign/`)

Evolution from `v1.0.0` preserving clean separation:

```text
src/airsign/
├── core/          # Pure stdlib: enums, config, events, interfaces, clock, errors, paths, logging
├── vision/        # OpenCV + MediaPipe CPU: camera_discovery, camera_source, frame_slot, frame_quality,
│                  #   model_loader, pose_math, pipeline, capture_worker, inference_worker, reid_port (opt-in)
├── tracking/      # Pure domain: face_tracker (multi-track IDs + entry/exit events), calibration
├── analysis/      # Pure domain: gaze_analyzer (+ blink/closure), gesture_analyzer (5 gestures + wave)
├── risk/          # Pure domain: risk_scorer (temporal accumulator), fsm (9 states), threat_classifier
├── policy/        # Pure domain: app_guard, profiles (5 presets + custom), scheduler, idle_guard
├── storage/       # config_store (atomic JSON v2 + v1 migrate), sqlite_repo (WAL v2 + rollups), storage_worker
├── windows/       # hotkeys, session_monitor, power_monitor, idle_detector, display_monitor,
│                  #   foreground_app, workstation, dwm, startup, single_instance, dpapi_store
├── protection/    # overlay_manager (+ countdown), screen_controller, lock_controller, action_manager
├── telemetry/     # metrics_collector (CPU/RAM/latency/FPS ring buffer), privacy_auditor
├── ui/            # theme, widgets (+ charts, radar, countdown), tray, quick_shield, main_window,
│                  #   pages/ (all 13 dedicated views)
└── app/           # event_bus, orchestrator_worker, controller (Qt bridge), bootstrap, self_test
```

---

## 4. Threading Model & Synchronization Contracts

| Thread | Priority | Responsibility | Lock / Queue Contract | Max Latency Budget |
| --- | --- | --- | --- | --- |
| `MainThread (Qt)` | Normal | 13 UI pages, Quick Shield, Overlays, Dimmer, Tray, `QAbstractNativeEventFilter` | Receives immutable snapshots via `QueuedConnection` | `< 16 ms` per paint |
| `AS-Capture` | Normal | UVC frame read, mirror flip, frame quality thumb, reconnect backoff | Writes `LatestFrameSlot` (size 1) & gated `PreviewFrameSlot` | Driver-paced (`10–30 fps`) |
| `AS-Inference` | Normal | Multi-rate MediaPipe CPU runner (`Face`, `Landmarker`, `Hand`), monotonic timestamps | Reads `LatestFrameSlot`, pushes `VisionObservation` to `Queue(32)` | `≤ 40 ms` p95 |
| `AS-Engine` | Normal | Runs `tracking`, `analysis`, `policy`, `risk`, `fsm`; 100 ms heartbeat timer | Single-writer to domain state; pushes `AuditRecord` to `Queue(512)` | `< 2 ms` per tick |
| `AS-Storage` | Low | Batched SQLite WAL writes (`executemany`), retention pruning, daily rollups | Exclusive write connection to `airsign.db` | Async (never blocks Engine) |
| `AS-Hotkeys` | Normal | Dedicated Win32 `GetMessageW` loop for `RegisterHotKey` (`MOD_NOREPEAT`) | Emits `action_id` into Engine command queue | `< 5 ms` dispatch |
| `AS-Telemetry` | Low | Samples `psutil` CPU/RAM/handles every `1 s`; checks stray media on audit demand | Pushes `PerfSample` to `RingBuffer(300)` | `< 5 ms` per sec |

---

## 5. Multi-Rate Inference Scheduler (CPU Budgeting)

| Power Profile | Capture | `FaceDetector` | `FaceLandmarker` | `HandLandmarker` | Re-ID (Opt-In) |
| --- | --- | --- | --- | --- | --- |
| **Eco** | `480×360 @ 10` | `5 Hz` | `3 Hz` | `2.5 Hz` (or Off) | Track re-acquire only |
| **Balanced** | `640×480 @ 15` | `10 Hz` | `6 Hz` | `5 Hz` | Track re-acquire only |
| **Performance** | `640×480 @ 24` | `15 Hz` | `12 Hz` | `8 Hz` | Track re-acquire only |
| **Protected / Idle** | `480×360 @ 8` | `4 Hz` | `0 Hz` (skipped) | `2 Hz` (only if unlock gesture on) | Off |
| **Locked / Meeting-Excluded** | **Paused (LED Off)** | `0 Hz` | `0 Hz` | `0 Hz` | Off |

---

## 6. Error Handling & Recovery Strategy

| Subsystem | Failure Mode | Handling Strategy | Recovery Path |
| --- | --- | --- | --- |
| `vision` | Camera read fail ×5 | Release handle, emit `RECONNECTING` | Exponential backoff `1→2→4→8→15 s` |
| `vision` | Single model corrupt/missing | Disable only that task; flag `DEGRADED_SECURITY` | Toast notice; user sees hash status in Privacy Center / About |
| `risk` / `fsm` | Illegal state transition | Reject & log error; preserve safe state | No silent state corruption |
| `protection` | `LockWorkStation()` returns `0` | Log `PROTECTION_FAILURE` + Win32 error code | Keep fullscreen Privacy Overlay active as fail-safe |
| `protection` | Secondary monitor unplugged | Catch `screenRemoved`, hide & `deleteLater()` stale window | Primary monitor overlay remains active |
| `storage` | Corrupt `config.json` | Try `.bak` → else regenerate clamped defaults | Backup corrupt file as `config.corrupt.<ts>.json` |
| `storage` | Corrupt `airsign.db` | Rename to `.corrupt.<ts>.db`, recreate fresh `v2` schema | Protection continues uninterrupted |
| `windows` | Hotkey conflict | Log warning, mark badge `CONFLICT` in Gesture Studio | App runs normally without that hotkey |
| `app` | Unhandled fatal error | Write redacted traceback to `logs\crash.log` | OS tears down user-mode overlays cleanly |
