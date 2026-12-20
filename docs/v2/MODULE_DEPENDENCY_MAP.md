# AirSign 2.0 — Module Dependency Map & Interface Contracts

**Document ID:** AS2-MOD-001  
**Version:** 2.0.0-draft

---

## 1. Strict Acyclic Dependency Graph

Dependencies flow strictly downward / inward toward `airsign.core`. **Zero circular imports** are permitted (verified by CI import test).

```mermaid
flowchart TB
    APP["airsign.app\n(Composition Root, EventBus, Orchestrator)"]
    UI["airsign.ui\n(13 Pages, QuickShield, Tray, Charts, Radar)"]
    PROT["airsign.protection\n(Overlay, Dimmer, Lock, ActionManager)"]
    WIN["airsign.windows\n(Hotkeys, WTS, Power, Idle, Display, Foreground, DPAPI, DWM)"]
    TEL["airsign.telemetry\n(MetricsCollector, PrivacyAuditor)"]
    STR["airsign.storage\n(ConfigStore v2, SqliteRepo v2, StorageWorker)"]
    POL["airsign.policy\n(AppGuard, Profiles, Scheduler, IdleGuard)"]
    RSK["airsign.risk\n(RiskScorer v2, ThreatClassifier, PrivacyFSM)"]
    ANL["airsign.analysis\n(GazeAnalyzer, BlinkDetector, GestureAnalyzer)"]
    TRK["airsign.tracking\n(FaceTracker, EntryExit, Calibration)"]
    VIS["airsign.vision\n(Camera, FrameSlots, Quality, Models, Pipeline, Workers)"]
    CORE["airsign.core\n(Stdlib Only: Enums, Events, Config, Interfaces, Clock, Errors, Paths)"]

    APP --> UI & PROT & WIN & TEL & STR & POL & RSK & ANL & TRK & VIS
    UI --> CORE
    PROT --> CORE & WIN
    WIN --> CORE
    TEL --> CORE & STR
    STR --> CORE
    POL --> CORE
    RSK --> CORE
    ANL --> CORE
    TRK --> CORE
    VIS --> CORE
```

---

## 2. Module Responsibilities, Inputs, Outputs & Forbidden Imports

| Package | Responsibility | Primary Inputs | Primary Outputs | Allowed Deps | Forbidden Deps |
| --- | --- | --- | --- | --- | --- |
| `core` | Shared immutable DTOs, enums, protocols, config, clock, paths, redacted logging | — | DTOs, Protocols, `AppConfig` | stdlib | Qt, CV, MP, Win32, SQLite |
| `vision` | Camera discovery/capture, MediaPipe CPU tasks, pose math, frame quality, model SHA-256 check | `CameraConfig`, `SchedulerConfig`, raw UVC frames | `VisionObservation`, `CameraStatusEvent` | `core`, `cv2`, `mediapipe`, `numpy` | `ui`, `protection`, `windows`, `risk`, `storage` |
| `tracking` | Calibration-anchored primary user tracking, additional face IDs, `FaceEntered`/`FaceExited`, optional Re-ID port | `tuple[RawFaceDetection]`, `CalibrationProfile` | `FaceTrackingSignal`, `FaceEntryExitEvent` | `core`, `math`, `statistics` | `cv2`, `mediapipe`, `PySide6`, `win32` |
| `analysis` | Head-pose/gaze classification, EAR blink rate & closure, 5-gesture recognizer (incl. hand wave) | `HeadPose`, `EyeMetrics`, `tuple[RawHandDetection]` | `GazeSignal`, `BlinkSignal`, `GestureSignal` | `core`, `math` | `cv2`, `mediapipe`, `PySide6`, `win32` |
| `policy` | App Guard rules, 5 preset + custom profiles, scheduled monitoring windows, idle evaluation | `ActiveAppInfo`, `wall_time`, `idle_seconds`, `display_count` | `PolicyContext` (`m_app`, `excluded`, `active_mode`) | `core`, `datetime` | `cv2`, `PySide6`, `win32` |
| `risk` | Confidence-weighted multi-signal risk score, temporal accumulator, threat tiers, 9-state FSM | `RiskSignalInput`, `PolicyContext`, `UserCommand` | `ProtectionDecision`, `StateTransitioned` | `core`, `math` | `cv2`, `PySide6`, `win32`, `sqlite3` |
| `storage` | Atomic JSON config (`v1→v2` migrate + bounds clamp), SQLite WAL `v2` repo, daily rollups, async batch writer | `AppConfig`, `AuditRecord`, `HistoryFilter` | Persisted JSON/DB, `list[ActivityEvent]`, `DailyStats` | `core`, `json`, `sqlite3`, `csv` | `ui`, `cv2`, `mediapipe`, `win32` |
| `windows` | Win32/PyWin32 adapters: hotkeys, WTS lock, power suspend/resume, idle time, display hot-plug, foreground exe, DPAPI, DWM, startup, mutex | Win32 messages, `HotkeyConfig` | `SystemEvent`, `ActiveAppInfo`, `bool` | `core`, `ctypes`, `pywin32`, `winreg` | `ui`, `vision`, `risk`, `storage` |
| `protection` | Executes overlay (with recovery countdown), screen dim, opt-in OS lock, fallback on failure | `ProtectionDecision`, `OverlayConfig`, `DimConfig` | Visual shields, `LockResult`, `ProtectionFailureEvent` | `core`, `PySide6` (overlays), `windows` port | `vision`, `risk` |
| `telemetry` | Samples CPU/RAM/FPS/latency ring buffer; executes Privacy Center self-audit | `psutil.Process`, `airsign` data dir, `VisionObservation` | `PerfSample`, `PrivacyAuditReport` | `core`, `psutil`, `storage` (read-only) | `ui`, `vision` |
| `ui` | 13 glassmorphism pages, Quick Shield, QPainter charts, Privacy Radar, Tray, theme | Read-only `LiveSnapshot`, `PerfSnapshot`, `ActivityEvent` | `UserCommand`, `AppConfig` mutations (via controller signal) | `core`, `PySide6` | Direct `cv2.VideoCapture`, `mediapipe`, `sqlite3` writes |
| `app` | Composition root, event bus, thread orchestration, ordered shutdown, `--self-test` | All modules | Running desktop application | All | Embedding pure CV/risk formulas |

---

## 3. Canonical Protocol Interfaces (`airsign/core/interfaces.py`)

```python
class CameraSource(Protocol):
    def list_devices(self, active_index: int | None = None) -> list[CameraDeviceInfo]: ...
    def open(self, device_index: int, width: int, height: int, fps: int) -> bool: ...
    def read(self) -> tuple[bool, Any]: ...
    def release(self) -> None: ...
    def is_opened(self) -> bool: ...

class ReIdProvider(Protocol):  # Optional P2 opt-in ONLY
    def is_enabled(self) -> bool: ...
    def enroll(self, aligned_crop: Any) -> bytes: ...        # DPAPI-encrypted blob
    def verify(self, aligned_crop: Any, template: bytes) -> float: ...
    def purge(self) -> None: ...

class ProtectionExecutorPort(Protocol):
    def apply(self, decision: ProtectionDecision) -> ActionResult: ...
    def clear_visuals(self) -> None: ...
    def safe_shutdown(self) -> None: ...

class OsLockPort(Protocol):
    def lock_workstation(self) -> tuple[bool, str]: ...

class ForegroundAppPort(Protocol):
    def get_active_app(self) -> ActiveAppInfo | None: ...

class IdleTimePort(Protocol):
    def get_idle_seconds(self) -> float: ...

class EventBusPort(Protocol):
    def publish(self, event: DomainEvent) -> None: ...
    def subscribe(self, event_type: type[Any], handler: Callable[[Any], None]) -> None: ...
```

---

## 4. Event Catalog Summary

| Event | Producer | Consumers | Key Fields |
| --- | --- | --- | --- |
| `CameraStatusEvent` | `CaptureWorker` | `Engine`, `UI`, `Storage` | `state`, `device_index`, `fps`, `luminance`, `quality`, `error` |
| `VisionObservation` | `InferenceWorker` | `Engine`, `Telemetry` | `seq`, `ts_mono`, `faces`, `head_pose`, `eye_metrics`, `hands`, `inference_ms` |
| `FaceEntryExitEvent` | `FaceTracker` | `Storage`, `UI (Radar)` | `track_id`, `kind` (`ENTER`/`EXIT`), `is_primary`, `duration_s`, `confidence` |
| `GazeSignal` | `GazeAnalyzer` | `RiskScorer`, `UI` | `direction`, `yaw_rel`, `pitch_rel`, `ear`, `blinks_per_min`, `eye_closure_s` |
| `GestureSignal` | `GestureAnalyzer` | `Engine`, `UI (Studio)` | `gesture`, `confidence`, `dwell_progress`, `triggered`, `cooldown_s` |
| `PolicyContext` | `PolicyEvaluator` | `RiskScorer`, `UI` | `mode`, `active_app`, `decision`, `risk_multiplier`, `idle_triggered` |
| `StateTransitioned` | `PrivacyFSM` | `ActionManager`, `Storage`, `UI` | `prev_state`, `new_state`, `threat_level`, `reason`, `risk_score`, `manual_latch` |
| `ProtectionCommand` | `PrivacyFSM` | `ActionManager` | `action`, `dim_opacity`, `recovery_remaining_s`, `reason`, `message` |
| `ProtectionFailureEvent` | `ActionManager` | `Engine`, `Storage`, `UI` | `failed_action`, `error_code`, `fallback_action` |
| `SystemEvent` | `windows/*` | `Engine`, `Capture` | `kind` (`HOTKEY`, `OS_LOCK`, `OS_UNLOCK`, `SUSPEND`, `RESUME`, `DISPLAY_CHANGED`) |
| `PerfSample` | `TelemetrySampler` | `UI (Performance)`, `Storage` | `ts_mono`, `cpu_pct`, `rss_mb`, `fps`, `inf_p50_ms`, `inf_p95_ms` |
