# AirSign 2.0 — System Architecture

**Document ID:** AS2-SYS-001  
**Version:** 2.0.0-draft  
**Architecture Style:** Modular, Event-Driven, Single-Process Multi-Threaded Desktop Architecture

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph OS["Windows 10/11 OS & Hardware Layer"]
        CAM["UVC Webcam (DirectShow / MSMF)"]
        WIN["Win32 / PyWin32 / ctypes\n(Hotkeys, WTS, Power, Idle, DWM, Lock)"]
        DISP["Multi-Monitor Virtual Desktop"]
    end

    subgraph Workers["Background Worker Threads"]
        CAP["CaptureWorker\n(Thread: AS-Capture)"]
        INF["InferenceWorker\n(Thread: AS-Inference)\nMediaPipe Tasks CPU"]
        ENG["Orchestrator / EventBus\n(Thread: AS-Engine)"]
        DBW["StorageWorker\n(Thread: AS-Storage)"]
        TEL["TelemetrySampler\n(1 Hz CPU/RAM/Latency)"]
    end

    subgraph Domain["Pure Domain Layer (Zero Qt / Zero Win32)"]
        TRK["Face & Entry/Exit Tracker\n(+ Optional Opt-In Re-ID Port)"]
        GZE["Head-Pose, Gaze, Blink\n& Eye-Closure Analyzer"]
        GST["5-Gesture Recognizer\n(Palm, 2F, Thumb, Fist, Wave)"]
        RSK["Multi-Signal Risk Engine\n(Temporal Accumulator + Tiers)"]
        POL["App Guard, Automation,\nIdle & Schedule Evaluator"]
        FSM["9-State Privacy FSM\n(incl. DEGRADED_SECURITY & RECOVERY_PENDING)"]
    end

    subgraph UI["Qt Main Thread (PySide6 — Never Blocked)"]
        BRG["QtSignalBridge (QueuedConnection)"]
        WIN_UI["MainWindow (13 Glassmorphism Pages)"]
        QS["Quick Shield Floating Widget"]
        OVL["OverlayManager & ScreenDimmer\n(1 Widget per QScreen)"]
        TRAY["SystemTray & Toast Manager"]
    end

    subgraph Local["100% Offline Local Persistence"]
        CFG["config.json (+ .bak)"]
        DB["airsign.db (SQLite WAL v2)"]
        MOD["Bundled Models (SHA-256 Verified)"]
    end

    CAM -->|BGR| CAP
    CAP -->|LatestFrameSlot size=1| INF
    MOD --> INF
    INF -->|VisionObservation| ENG

    ENG --> TRK & GZE & GST & POL
    TRK & GZE & GST & POL --> RSK
    RSK --> FSM
    WIN -->|Hotkey / WTS / Idle / Power / Foreground| ENG

    FSM -->|ProtectionCommand| BRG
    FSM -->|AuditRecord| DBW
    TEL -->|PerfSample| BRG
    TEL -->|Rollup| DBW

    BRG --> WIN_UI & QS & OVL & TRAY
    CAP -.->|Gated PreviewCopy| WIN_UI

    OVL --> DISP
    ENG -->|LockWorkStation / DWM| WIN
    DBW --> DB
    ENG <--> CFG
```

---

## 2. Architectural Design Principles

1. **Strict Inward Dependency Rule:** Domain modules (`core`, `tracking`, `analysis`, `risk`, `policy`, `fsm`) never import `PySide6`, `cv2`, `mediapipe`, `pywin32`, or `sqlite3`.
2. **Non-Blocking UI Guarantee:** Zero CV inference, camera blocking reads, Win32 discovery scans, or SQLite disk commits run on the Qt Main Thread.
3. **Bounded Queues & Latest-Frame Backpressure:**
   - Capture → Inference: `LatestFrameSlot` (size `1`, drop-oldest).
   - Inference → Engine: `Queue(maxsize=32)` (immutable DTOs, zero NumPy arrays).
   - Engine → Storage: `Queue(maxsize=512)` (priority-aware: never drop `STATE_CHANGED` or `PROTECTION_TRIGGERED`).
   - Capture → Live Preview: gated `PreviewFrameSlot` (size `1`, disabled whenever hidden or minimized).
4. **Zero-Persistence Raw Media:** Frames stay in volatile RAM and overwrite every capture cycle; optional opt-in Re-ID stores at most one DPAPI-encrypted vector.
5. **Fail-Safe Degradation:** Camera loss, missing hand model, busy hotkey, failed `LockWorkStation()`, or corrupt config transitions cleanly to `DEGRADED_SECURITY` / `ERROR` / fallback overlay — **never** traps the user or crashes the process.
6. **Ordered Deadlock-Free Shutdown:**
   1. Unregister global hotkeys & WTS/power filters.
   2. Signal `AS-Capture` stop & release `VideoCapture` handle (LED off).
   3. Signal `AS-Inference` stop & close MediaPipe tasks.
   4. Drain `AS-Engine` → issue `safe_shutdown()` clearing all overlays & dimmers.
   5. Flush `AS-Storage` queue, update session end timestamp, close SQLite WAL.
   6. Release single-instance mutex & exit Qt event loop.

---

## 3. Core Architecture Decision Records (ADRs)

| ADR | Decision | Rationale |
| --- | --- | --- |
| **AS2-ADR-01** | Keep single-process multi-threaded architecture (not multi-process IPC) | Eliminates serialization overhead and complex orphan-process management; bounded queues + single-thread multi-rate scheduler keep CPU low |
| **AS2-ADR-02** | Upgrade `v1.0.0` `ctypes` Win32 layer with selective `PyWin32` (`win32api`, `win32con`, `win32gui`, `win32crypt`) | Clean DPAPI support for optional Re-ID + robust window/message constants while keeping fast `ctypes` wrappers where simpler |
| **AS2-ADR-03** | Render Performance charts using lightweight custom `QPainter` widgets | Zero `QtWebEngine`/heavy chart deps; `< 2 ms` paint time; matches dark glassmorphism palette pixel-perfectly |
| **AS2-ADR-04** | Solid opaque frosted navy shield as default overlay | Guarantees zero pixel leakage and avoids spyware-like `BitBlt` screen-scraping APIs |
| **AS2-ADR-05** | `DEGRADED_SECURITY` distinct from `ERROR` | Camera obstruction or single-model failure degrades protection transparently while keeping manual emergency controls & working detectors alive |
| **AS2-ADR-06** | Schema-versioned SQLite `v2` migration from `v1.0.0` | Existing `v1.0.0` users keep their `config.json` and `activity_events` history seamlessly on upgrade |
| **AS2-ADR-07** | Optional face re-ID strictly off-by-default & consent-gated | Avoids accidental biometric data processing under GDPR/BIPA |
