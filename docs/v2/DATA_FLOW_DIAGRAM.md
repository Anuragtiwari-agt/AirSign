# AirSign 2.0 — Data Flow Diagrams

**Document ID:** AS2-DFD-001  
**Version:** 2.0.0-draft

---

## 1. Real-Time Detection → Risk → Protection Pipeline

```mermaid
sequenceDiagram
    autonumber
    participant Cam as UVC Webcam
    participant Cap as AS-Capture Thread
    participant Inf as AS-Inference Thread
    participant Eng as AS-Engine Thread
    participant Win as Win32 Adapters
    participant Prt as Qt Main Thread (Overlay/UI)
    participant DB as AS-Storage Thread

    Cam->>Cap: read() BGR frame
    Cap->>Cap: mirror flip + 64x48 quality check
    Cap->>Inf: LatestFrameSlot.publish(seq, ts, frame)
    opt Live Monitor Visible & Not Minimized
        Cap->>Prt: PreviewFrameSlot (<= 15 fps RGB ref)
    end
    Inf->>Inf: Multi-rate MediaPipe CPU (Face/LM/Hand)
    Inf->>Eng: Queue(32).put(VisionObservation)
    Eng->>Win: poll active exe (2 Hz) & idle time (1 Hz)
    Eng->>Eng: FaceTracker (entry/exit + primary anchor)
    Eng->>Eng: GazeAnalyzer (pose + iris + blink + closure)
    Eng->>Eng: GestureAnalyzer (5 gestures + wave buffer)
    Eng->>Eng: PolicyEvaluator (mode + schedule + App Guard)
    Eng->>Eng: RiskScorer -> PrivacyFSM step
    Eng->>Prt: QueuedConnection(ProtectionDecision, LiveSnapshot)
    Eng->>DB: Queue(512).put(AuditRecord)
    alt PROTECTION_ACTIVE (OVERLAY)
        Prt->>Prt: Show frosted shield on all QScreens (<= 150 ms)
    else RECOVERY_PENDING
        Prt->>Prt: Update Recovery Countdown ring
    else LOCK_OS (manual or explicit opt-in)
        Prt->>Win: LockWorkStation()
        Win-->>Eng: WTS_SESSION_LOCK
        Eng->>Cap: pause_capture() (LED off)
    end
    DB->>DB: Batched SQLite WAL INSERT + daily rollup
```

---

## 2. Privacy Boundary & Data Classification Flow

```mermaid
flowchart LR
    subgraph VolatileRAM["Volatile RAM ONLY (Never Persisted)"]
        RAW["Raw Webcam Frame\n(BGR/RGB ndarray)"]
        LMS["478 Face / 21 Hand\n3D Landmarks"]
        WIN_T["Optional Runtime\nWindow Handle/PID"]
    end

    subgraph EphemeralDTO["Abstract Telemetry (In-Memory)"]
        SIG["Confidence, Angles,\nTrack IDs, Gesture,\nRisk Score, Exe Basename"]
    end

    subgraph Disk["Local Disk (%LOCALAPPDATA%\\AirSign\\)"]
        CFG["config.json\n(settings + numeric baseline)"]
        DB["airsign.db\n(event metadata + daily stats)"]
        LOG["logs/airsign.log\n(redacted paths)"]
        REID["reid.bin (Optional Opt-In ONLY)\nDPAPI-encrypted single vector"]
    end

    RAW -->|MediaPipe CPU| LMS
    RAW -->|discarded on next frame| X1(["DROPPED"])
    LMS -->|math extract| SIG
    LMS -->|discarded after tick| X2(["DROPPED"])
    WIN_T -->|basename only| SIG
    SIG -->|batched metadata| DB
    SIG -->|profile/calibration| CFG
    SIG -->|errors/state| LOG
    SIG -.->|ONLY if user opted in| REID
```

**Guaranteed Zero-Egress Boundary:** There is **no** outbound network arrow anywhere in AirSign 2.0.

---

## 3. Configuration Hot-Reload Flow
1. User edits slider/toggle/mode in UI page → emits `ConfigUpdateRequest(new_cfg)`.
2. `ConfigStore.save(new_cfg)` validates & clamps bounds, writes `config.json.tmp`, `fsync()`, rotates `.bak`, atomic `os.replace()`.
3. `Orchestrator` swaps immutable `AppConfig` reference atomically and pushes lightweight update events to `AS-Capture` (only reopens camera if device/resolution/FPS changed), `AS-Inference` (cadence only), `AS-Engine` (weights/thresholds/policies), `AS-Hotkeys` (only if combo changed), and `UI`.
4. Records single `CONFIG_CHANGED` metadata event (section names only).

---

## 4. Backpressure & Drop Policy
| Boundary | Capacity | Full-Queue Behavior | Metric Tracked |
| --- | --- | --- | --- |
| `Capture → Inference` | `1` frame | Drop oldest (always infer newest) | `frames_skipped` |
| `Capture → Live Preview` | `1` frame | Drop oldest; disabled when hidden/minimized | `preview_fps` |
| `Inference → Engine` | `32` DTOs | Drop oldest observation | `obs_dropped` |
| `Engine → Storage` | `512` records | Drop lowest-severity `INFO` first; **never** drop `STATE_CHANGED`/`CRITICAL` | `audit_dropped` |
| `Telemetry → UI` | `300` samples | Circular ring overwrite (5 min history) | — |
