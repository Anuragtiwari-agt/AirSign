# AirSign — System Architecture

**Document ID:** AIRSIGN-ARCH-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Architectural Philosophy

AirSign uses a **layered, event-driven, single-process multi-threaded architecture** engineered for deterministic real-time computer vision on Windows desktop CPUs with strict privacy isolation.

Core principles:
1. **Strict Separation of Concerns:** Computer vision inference produces *immutable observations*; detection analyzers produce *semantic signals*; the privacy engine computes *risk and state*; the protection engine executes *OS/UI mitigations*. No lower layer imports UI or Win32 action code.
2. **Non-Blocking UI Guarantee:** Capture, CV inference, and SQLite persistence run on dedicated background threads. The Qt Main Thread only handles painting, lightweight state reads, system tray events, and overlay display.
3. **Latest-Frame-Only Backpressure:** Bounded 1-slot mailboxes replace unbounded queues between capture and inference so latency never spirals under CPU spikes.
4. **Zero-Persistence Raw Video:** Frame buffers live in volatile memory only, overwritten in place or garbage-collected immediately after inference. Only abstract telemetry (angles, counts, risk scores, state transitions) crosses into logging/storage.
5. **Graceful Degradation:** Loss of camera, missing hand model, busy hotkey, or failed DWM backdrop degrades only that subsystem—never the entire application.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Hardware_OS["Windows 10/11 OS & Hardware Layer"]
        CAM["UVC Webcam (DirectShow / MSMF)"]
        WINAPI["Win32 / DWM / WTS APIs"]
        DISPLAYS["Multi-Monitor Virtual Desktop"]
    end

    subgraph Workers["Background Worker Threads"]
        CAP["Camera Capture Worker\n(Thread: AirSign-Capture)"]
        CV["CV Inference Pipeline\n(Thread: AirSign-Inference)\nMediaPipe CPU Tasks"]
        CTRL["Privacy Orchestrator & Event Bus\n(Thread: AirSign-Engine)"]
        DBW["Async Persistence Writer\n(Thread: AirSign-Storage)"]
    end

    subgraph CoreLogic["Pure Domain Layer (No Qt / No Win32)"]
        FACE["Face Tracker &\nExtra-Face Analyzer"]
        GAZE["Head-Pose & Gaze\nAnalyzer + Smoother"]
        GEST["Hand Gesture\nRecognizer"]
        POLICY["Protected App\nPolicy Evaluator"]
        RISK["Risk Scorer &\nPrivacy FSM"]
    end

    subgraph Presentation["Qt Main Thread (PySide6 UI)"]
        BRIDGE["Qt Signal Bridge\n(QueuedConnection)"]
        SHELL["Main Window\n(8 Glassmorphism Pages)"]
        PREVIEW["Opt-In Live Monitor\n(Frame Throttled)"]
        OVERLAY["Protection Overlays\n(1 per QScreen)"]
        TRAY["System Tray & Toast\nNotification Manager"]
    end

    subgraph Storage["Local Offline Storage"]
        JSON["config.json (+ .bak)"]
        SQLITE["airsign.db (SQLite WAL)"]
        MODELS["Bundled .task Models\n(Read-Only Local)"]
    end

    CAM -->|BGR Frame| CAP
    CAP -->|LatestFrameSlot| CV
    MODELS --> CV
    CV -->|DetectionSnapshot| CTRL

    CTRL --> FACE
    CTRL --> GAZE
    CTRL --> GEST
    WINAPI -->|Foreground Process| POLICY
    POLICY --> RISK
    FACE --> RISK
    GAZE --> RISK
    GEST --> RISK

    RISK -->|ProtectionCommand| BRIDGE
    RISK -->|DomainEvent| DBW
    WINAPI -->|Global Hotkey / Session Lock| CTRL

    BRIDGE --> SHELL
    BRIDGE --> OVERLAY
    BRIDGE --> TRAY
    CAP -.->|RGB Preview Copy\nONLY if Live Monitor open| PREVIEW

    OVERLAY --> DISPLAYS
    CTRL -->|LockWorkStation / DWM| WINAPI
    DBW --> SQLITE
    CTRL <--> JSON
```

---

## 3. Architectural Layers & Dependency Rules

Dependency direction strictly flows **downward / inward** toward pure domain dataclasses. Circular imports are forbidden and enforced via code review + import tests.

```mermaid
flowchart LR
    UI["airsign.ui\n(PySide6 Pages, Overlays, Tray)"] --> APP["airsign.app\n(Bootstrap, Services, Event Bus)"]
    APP --> PROT["airsign.protection\n(Action Executor, Win32 Adapter)"]
    APP --> WIN["airsign.windows\n(Hotkeys, Session, DWM, Foreground)"]
    APP --> ENG["airsign.privacy\n(Risk Scorer, FSM, App Policy)"]
    APP --> CV["airsign.vision\n(Camera, MediaPipe Runners)"]
    APP --> CFG["airsign.storage\n(Config JSON, SQLite Repo)"]
    PROT --> CORE["airsign.core\n(Events, DTOs, Interfaces, Errors)"]
    WIN --> CORE
    ENG --> CORE
    CV --> CORE
    CFG --> CORE
```

| Layer | Allowed Dependencies | Forbidden Dependencies |
| --- | --- | --- |
| `airsign.core` | Python stdlib only | PySide6, OpenCV, MediaPipe, pywin32, sqlite3 |
| `airsign.vision` | `core`, `cv2`, `mediapipe`, `numpy` | `ui`, `protection`, `windows` (except optional camera name enumerator adapter via interface) |
| `airsign.privacy` | `core`, `math`, `time` (injectable clock!) | `cv2`, `mediapipe`, `PySide6`, `pywin32`, `sqlite3` |
| `airsign.storage` | `core`, `json`, `sqlite3`, `pathlib` | `ui`, `cv2`, `mediapipe`, `pywin32` |
| `airsign.windows` | `core`, `ctypes`, `pywin32` (`win32gui`, `win32con`, etc.) | `ui`, `cv2`, `mediapipe`, `privacy` |
| `airsign.protection` | `core`, `windows` (via protocol), UI overlay port | `cv2`, `mediapipe` |
| `airsign.ui` | `core`, `PySide6`, read-only view models / command dispatcher | Direct `mediapipe`, direct `cv2.VideoCapture`, direct `sqlite3` writes |
| `airsign.app` | Wires all layers together (Composition Root) | Embedding domain algorithms |

> **Why this matters for testing:** Because `airsign.privacy` has zero hardware, Qt, or Win32 dependencies and accepts an injectable monotonic clock, the entire threat-scoring and FSM logic can be deterministically unit-tested in milliseconds.

---

## 4. Threading & Concurrency Model

AirSign runs **4 explicit worker/service contexts** plus the **Qt Main Thread**:

| Thread Name | Responsibility | Blocking Allowed? | Shutdown Priority |
| --- | --- | --- | --- |
| `MainThread (Qt)` | Main window, glassmorphism widgets, Live Monitor painter, Protection Overlays, Dimmer windows, System Tray icon, Win32 hidden message window (hotkeys & WTS session events) | **No** (max target tick < 16 ms) | Stopped last (`app.quit()`) |
| `AirSign-Capture` | Opens UVC camera, grabs frames at target cap, checks luminance/health, writes latest frame to `LatestFrameSlot`, emits throttled preview copy *only* when Live Monitor subscriber is active | Yes (camera driver `read()`) | Step 2 (stop capture, release `VideoCapture`) |
| `AirSign-Inference` | Pulls latest frame from `LatestFrameSlot`, runs scheduled MediaPipe tasks (`FaceDetector`, `FaceLandmarker`, `HandLandmarker`) on CPU, packages `VisionObservation`, posts to engine queue | Yes (CPU inference) | Step 1 (stop loop so no new events enter engine) |
| `AirSign-Engine` | Single-threaded deterministic event consumer: updates FaceTracker, GazeAnalyzer, GestureAnalyzer, AppPolicy, RiskScorer, PrivacyFSM; emits `ProtectionCommand`, `UIStateSnapshot`, and `StorageEvent` | Minimal (lightweight pure Python) | Step 3 (drain pending transitions, issue disarm) |
| `AirSign-Storage` | Consumes bounded audit queue, executes batched SQLite WAL writes (`executemany`), runs periodic retention pruning | Yes (disk I/O) | Step 4 (flush remaining events & close DB) |

### Synchronization Primitives (Deadlock Prevention)
- **Capture → Inference:** `LatestFrameSlot` (single `threading.Lock` protecting a single `(seq, timestamp_ms, ndarray)` slot + `threading.Event` notification). Never holds lock during `cv2.read()` or MediaPipe inference.
- **Inference → Engine:** `queue.Queue(maxsize=32)` carrying small immutable `VisionObservation` objects (no numpy frames!). If full, drop oldest observation and increment dropped-telemetry counter.
- **Engine → Storage:** `queue.Queue(maxsize=256)` carrying immutable `AuditRecord` objects. If full during extreme burst, drop low-severity diagnostic events first; never drop `STATE_TRANSITION` or `PROTECTION_TRIGGERED`.
- **Engine → UI:** `QtSignalBridge` emits immutable `StateSnapshot` / `TelemetrySnapshot` via `Qt.ConnectionType.QueuedConnection` (thread-safe Qt event loop marshaling).
- **Capture → Live Monitor:** Separate 1-slot `PreviewFrameSlot` protected by `preview_enabled: threading.Event`. Zero frame copies happen when Live Monitor is hidden/closed.
- **Config Hot-Reload:** Immutable `AppConfig` frozen dataclass swapped atomically via reference replacement (`self._config = new_config`) + `ConfigUpdatedEvent` dispatched to `AirSign-Engine`, `AirSign-Capture`, and `AirSign-Inference`.

---

## 5. End-to-End Data Flow

```mermaid
sequenceDiagram
    autonumber
    participant Cam as UVC Webcam
    participant Cap as Capture Thread
    participant Inf as Inference Thread
    participant Eng as Engine Thread (FSM)
    participant DB as Storage Thread
    participant UI as Qt Main Thread
    participant OS as Win32 API

    Cam->>Cap: read() BGR frame (640x480)
    Cap->>Cap: Compute mean luminance & seq++
    Cap->>Inf: overwrite LatestFrameSlot(frame, ts)
    opt Live Monitor Visible
        Cap->>UI: enqueue RGB copy (<= 15 fps)
    end
    Inf->>Inf: Run scheduled MediaPipe CPU tasks
    Inf->>Eng: put(VisionObservation)
    Eng->>Eng: Track primary face & count extra faces
    Eng->>Eng: Smooth yaw/pitch/roll & classify gaze
    Eng->>Eng: Evaluate palm gesture & cooldown
    Eng->>OS: Query foreground PID/exe (cached 500 ms)
    Eng->>Eng: Compute RiskScore & step PrivacyFSM
    alt Threat Crosses Threshold
        Eng->>UI: ProtectionCommand(ACTIVATE_OVERLAY, reason)
        Eng->>DB: AuditEvent(PROTECTION_TRIGGERED)
        UI->>UI: Show multi-monitor overlays (<= 150 ms)
    else Critical Lock Policy
        Eng->>DB: AuditEvent(LOCK_REQUESTED)
        Eng->>OS: LockWorkStation()
        OS-->>UI: WTS_SESSION_LOCK
        UI->>Eng: SessionEvent(LOCKED)
        Eng->>Cap: pause_camera()
    end
    Eng->>UI: TelemetrySnapshot (throttled <= 10 Hz)
```

---

## 6. Privacy Protection Finite State Machine (FSM)

```mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> MONITORING : Arm / Start Monitoring
    DISABLED --> ERROR : Camera Init Fatal Error

    ERROR --> MONITORING : Camera Reconnected
    ERROR --> DISABLED : User Stops

    MONITORING --> PAUSED : User Pause / Excluded App / Battery Pause
    PAUSED --> MONITORING : User Resume / App Closed

    MONITORING --> WARNING : risk >= warning_threshold\n(debounced)
    WARNING --> MONITORING : risk < warning_clear_threshold\nfor clear_hold_s
    WARNING --> PROTECTED : risk >= protect_threshold\nOR instant trigger

    MONITORING --> PROTECTED : Instant trigger\n(Palm / Hotkey / Instant Extra Face)

    PROTECTED --> MONITORING : Safe for clear_hold_s\nAND min_hold_s elapsed\nAND auto_restore == True
    PROTECTED --> MONITORING : Manual Dismiss\n(if no active instant threat)
    PROTECTED --> LOCKING : Lock action triggered\n(Policy / Extended Away / Panic Lock)

    WARNING --> LOCKING : Lock action triggered
    MONITORING --> LOCKING : Manual Lock Hotkey

    LOCKING --> LOCKED : WTS_SESSION_LOCK confirmed\n(or fallback timer)
    LOCKED --> MONITORING : WTS_SESSION_UNLOCK\n(auto-resume enabled)
    LOCKED --> PAUSED : WTS_SESSION_UNLOCK\n(auto-resume disabled)

    MONITORING --> DISABLED : Quit / Disable
    WARNING --> DISABLED : Quit / Disable
    PROTECTED --> DISABLED : Quit / Disable
    PAUSED --> DISABLED : Quit / Disable
```

### State Action Matrix

| State | Camera Active | Inference Active | Tray Icon Color | Screen Mitigation |
| --- | --- | --- | --- | --- |
| `DISABLED` | No | No | Slate Grey | None |
| `PAUSED` | No (LED off) | No | Muted Grey-Blue | None |
| `ERROR` | Retrying (backoff) | No | Orange Outline | None (toast alert) |
| `MONITORING` | Yes | Yes (profile cadence) | Emerald Green | None |
| `WARNING` | Yes | Yes (boosted cadence) | Amber | Optional toast or subtle dim |
| `PROTECTED` | Yes (to detect recovery) | Yes (lightweight face check) | Threat Red | Fullscreen Overlay or Heavy Dim |
| `LOCKING` | Stopping | Stopping | Threat Red | Invoke `LockWorkStation()` |
| `LOCKED` | No (LED off) | No | Slate Cyan | Windows OS Lock Screen active |

> **Security Invariant:** Entering `PROTECTED` via **Manual Panic Hotkey** sets `manual_lock_latch = True`. Even if the webcam sees only the primary user sitting calmly, AirSign will **never auto-dismiss** a manually latched overlay until explicitly dismissed via hotkey, button, or unlock action.

---

## 7. Event Bus & Inter-Module Contracts

All cross-module communication uses frozen Python `@dataclass(slots=True, frozen=True)` event objects stamped with `event_id` (monotonic int or UUID4 short) and `ts_mono` (`time.monotonic()`) plus `ts_wall` (UTC epoch ms for SQLite display).

### Core Event Catalog

| Event Name | Producer | Consumers | Key Payload Fields |
| --- | --- | --- | --- |
| `CameraStatusChanged` | `CaptureWorker` | `Engine`, `UI`, `Storage` | `state`, `device_id`, `fps`, `width`, `height`, `luminance`, `error_code` |
| `VisionObservation` | `InferenceWorker` | `Engine` | `seq`, `ts_mono`, `faces[]`, `primary_landmarks?`, `hands[]`, `inference_ms`, `frame_quality` |
| `FaceSignalUpdated` | `FaceTracker` | `RiskScorer`, `UI` | `primary_present`, `primary_bbox`, `extra_face_count`, `extra_faces[]`, `loss_duration_s`, `confidence` |
| `GazeSignalUpdated` | `GazeAnalyzer` | `RiskScorer`, `UI` | `direction`, `yaw_deg`, `pitch_deg`, `roll_deg`, `away_duration_s`, `calibrated` |
| `GestureSignalUpdated` | `GestureAnalyzer` | `RiskScorer`, `UI` | `gesture`, `confidence`, `dwell_progress`, `triggered`, `cooldown_remaining_s` |
| `AppPolicyEvaluated` | `PolicyEvaluator` | `Engine`, `UI` | `process_name`, `window_title_redacted`, `policy_effect` (`NORMAL`, `STRICT`, `EXCLUDED`) |
| `StateTransitioned` | `PrivacyFSM` | `ProtectionExecutor`, `UI`, `Storage` | `prev_state`, `next_state`, `reason`, `risk_score`, `manual_latch` |
| `ProtectionCommand` | `PrivacyFSM` | `ProtectionExecutor` | `action` (`NONE`, `WARN_NOTIFY`, `DIM`, `OVERLAY`, `LOCK_OS`), `dim_opacity`, `reason`, `message` |
| `UserCommand` | `UI` / `Hotkeys` / `Tray` | `Engine` | `command` (`ARM`, `PAUSE`, `PROTECT_NOW`, `DISMISS`, `LOCK_NOW`, `RECALIBRATE`, `RELOAD_CONFIG`, `QUIT`) |
| `SystemPowerEvent` | `WinSessionMonitor` | `Engine` | `kind` (`SESSION_LOCK`, `SESSION_UNLOCK`, `SUSPEND`, `RESUME`, `DISPLAY_CHANGED`) |
| `AuditRecord` | `Engine` / `Protection` | `StorageWorker` | `ts_utc_ms`, `event_type`, `severity`, `state`, `risk_score`, `summary`, `metadata_json` |

---

## 8. Key Interfaces (Protocol Contracts)

Defined in `airsign/core/interfaces.py`:

```python
class CameraSource(Protocol):
    def list_devices(self) -> list[CameraDeviceInfo]: ...
    def open(self, device_index: int, width: int, height: int, fps: int) -> bool: ...
    def read(self) -> tuple[bool, Any]: ...
    def release(self) -> None: ...

class ProtectionPort(Protocol):
    def show_overlay(self, reason: str, message: str, manual_latch: bool) -> None: ...
    def show_dim(self, opacity: float, click_through: bool) -> None: ...
    def clear_visual_shields(self) -> None: ...
    def lock_workstation(self) -> bool: ...

class ForegroundAppPort(Protocol):
    def get_active_app(self) -> ActiveAppInfo | None: ...

class HotkeyPort(Protocol):
    def register(self, action_id: str, modifiers: int, vk_code: int) -> bool: ...
    def unregister_all(self) -> None: ...

class AuditRepository(Protocol):
    def append_batch(self, records: Sequence[AuditRecord]) -> None: ...
    def query(self, filters: HistoryFilter) -> list[AuditRecord]: ...
    def prune_older_than(self, cutoff_utc_ms: int) -> int: ...
    def clear_all(self) -> int: ...
```

---

## 9. Deployment & Packaging Architecture

- **Distribution Format:** PyInstaller **`--onedir`** directory bundled with read-only MediaPipe `.task` files inside `_internal/assets/models/`. (`--onefile` is intentionally avoided because extracting MediaPipe + OpenCV + PySide6 (~180–250 MB) to `%TEMP%` on every startup adds 6–12 seconds of latency and triggers false-positive antivirus heuristics.)
- **Writable User Data Path:** `%LOCALAPPDATA%\AirSign\` (never writes config, DB, or logs next to the executable, ensuring clean operation inside `C:\Program Files\AirSign\`).
  - `%LOCALAPPDATA%\AirSign\config.json` (+ `config.json.bak`)
  - `%LOCALAPPDATA%\AirSign\airsign.db` (+ `-wal`, `-shm`)
  - `%LOCALAPPDATA%\AirSign\logs\airsign.log` (rotating, 5 × 2 MB, zero PII/images)
- **Resource Path Resolution:** Centralized `airsign/core/paths.py` checks `getattr(sys, "frozen", False)` and `sys._MEIPASS` cleanly.
- **Installer (v1.0):** Inno Setup script wrapping the `--onedir` build with optional Start Menu shortcut and clean uninstaller.

---

## 10. Architectural Trade-Off Decisions (ADRs)

| ADR | Decision | Rationale | Alternative Rejected |
| --- | --- | --- | --- |
| **ADR-001** | PySide6 (Qt 6) for Desktop UI & Overlays | Native multi-monitor geometry, high-DPI support, QSS styling, smooth animations, strong Windows tray integration | Tkinter (dated UI), Electron (heavy RAM/CPU), CustomTkinter (weak multi-monitor overlay control) |
| **ADR-002** | MediaPipe Tasks API (`.task`, CPU delegate) | Actively maintained successor to legacy `mp.solutions`, clean multi-model control, reliable CPU inference on x64 | Legacy `mp.solutions` (deprecated), PyTorch/YOLO (huge bundle & high CPU), dlib (hard Windows build) |
| **ADR-003** | Solid frosted dark shield instead of live blurred desktop capture | Guarantees zero screen leakage and zero hidden `BitBlt`/screen-capture API usage that triggers AV alerts | Desktop screenshot + Gaussian blur (higher privacy/AV risk, laggy on multi-monitor 4K) |
| **ADR-004** | Adaptive multi-rate inference scheduler on single inference thread | Eliminates parallel OpenCV/TFLite thread contention on 4-core laptops; lets face/gaze/hand run at distinct Hz | 3 separate MediaPipe threads (causes CPU oversubscription and cache thrashing) |
| **ADR-005** | JSON for config + SQLite (WAL) for event history | Human-inspectable atomic config; fast indexed queries & retention pruning for thousands of audit events | Single SQLite blob (harder backup/recovery), JSON array log (O(n) rewrite risk) |
| **ADR-006** | `opencv-python-headless` | Eliminates unused HighGUI / Qt plugin conflicts with PySide6 while keeping full camera capture & image math | Full `opencv-python` (larger, redundant GUI backends) |
| **ADR-007** | Geometric primary-user tracking (no face recognition) | Aligns with privacy-by-design, avoids storing biometric templates (GDPR/BIPA exposure) | InsightFace/ArcFace embeddings (excessive CPU, biometric privacy liability) |
