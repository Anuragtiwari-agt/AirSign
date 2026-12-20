# AirSign — Project Directory Structure

**Document ID:** AIRSIGN-STR-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Repository Layout

Clean `src/` layout so tests always import the installed/editable `airsign` package cleanly and PyInstaller bundles predictably.

```text
AirSign/
├── docs/                                # (Optional future move; currently Phase 1 docs live at repo root)
├── PROJECT_REQUIREMENTS.md
├── SYSTEM_ARCHITECTURE.md
├── TECHNICAL_DESIGN.md
├── DEVELOPMENT_ROADMAP.md
├── PROJECT_STRUCTURE.md
├── DATABASE_DESIGN.md
├── UI_UX_SPECIFICATION.md
├── SECURITY_AND_PRIVACY.md
├── TESTING_STRATEGY.md
├── IMPLEMENTATION_CHECKLIST.md
│
├── pyproject.toml                       # Metadata, dependencies, ruff, mypy, pytest config
├── requirements.txt                     # Runtime pinned deps
├── requirements-dev.txt                 # pytest, pytest-qt, ruff, mypy, pyinstaller, psutil
├── README.md                            # Setup, offline model notice, build & usage instructions
├── .gitignore
│
├── assets/
│   ├── brand/                           # Final approved AirSign logos (SVG, PNG, ICO)
│   │   └── concepts/                    # Phase 1 logo design concept SVGs & sheet
│   ├── icons/                           # Minimal SVG UI icons (lucide/tabler monochrome set)
│   ├── models/                          # Offline MediaPipe .task bundles (+ checksums.json)
│   │   ├── blaze_face_short_range.task
│   │   ├── face_landmarker.task
│   │   ├── hand_landmarker.task
│   │   └── checksums.json               # Pinned SHA-256 digests verified before loading
│   └── themes/
│       ├── tokens.json                  # Centralized color/spacing/type design tokens
│       └── dark_glass.qss               # Compiled/loaded PySide6 stylesheet
│
├── scripts/
│   ├── download_models.py               # One-time dev script to fetch & SHA-256 verify .task models
│   ├── benchmark_pipeline.py            # CPU/FPS/latency profiler across power profiles
│   └── build_windows.ps1                # Automated PyInstaller --onedir build + --self-test verification
│
├── packaging/
│   ├── airsign.spec                     # Explicit PyInstaller spec (onedir, hidden imports, assets)
│   ├── version_info.txt                 # Windows EXE metadata resource
│   └── installer.iss                    # Inno Setup installer script (v1.0)
│
├── src/
│   └── airsign/
│       ├── __init__.py                  # __version__, app constants
│       ├── __main__.py                  # Entry point (`python -m airsign` & PyInstaller main)
│       │
│       ├── core/                        # PURE STDLIB — Zero Qt/CV/Win32/SQLite deps
│       │   ├── __init__.py
│       │   ├── config.py                # Frozen AppConfig dataclasses, validation, defaults
│       │   ├── enums.py                 # ProtectionState, CameraState, GazeDirection, ThreatReason, ActionType
│       │   ├── events.py                # Immutable event DTOs (VisionObservation, StateTransitioned, etc.)
│       │   ├── interfaces.py            # Protocol contracts (CameraSource, ProtectionPort, HotkeyPort, ...)
│       │   ├── paths.py                 # Source vs frozen (_MEIPASS) & %LOCALAPPDATA%\AirSign resolvers
│       │   ├── clock.py                 # MonotonicClock / FakeClock protocol for deterministic tests
│       │   ├── logging_setup.py         # Rotating file logger with username/path redaction
│       │   └── errors.py                # Typed AirSign exception hierarchy
│       │
│       ├── vision/                      # OpenCV + MediaPipe CPU + NumPy ONLY
│       │   ├── __init__.py
│       │   ├── camera_discovery.py      # Windows friendly webcam names + index mapping
│       │   ├── camera_source.py         # OpenCV VideoCapture wrapper (DSHOW / MSMF fallback)
│       │   ├── frame_slot.py            # LatestFrameSlot (bounded size-1) + PreviewFrameSlot
│       │   ├── frame_quality.py         # Fast 64x48 luminance & flat-signal obstruction detector
│       │   ├── model_loader.py          # SHA-256 verification + bytes buffer loader
│       │   ├── pose_math.py             # 4x4 matrix -> Euler angles + solvePnP fallback
│       │   ├── pipeline.py              # Multi-rate MediaPipe CPU runner (Face, Landmarker, Hand)
│       │   ├── capture_worker.py        # AirSign-Capture thread + reconnect backoff
│       │   └── inference_worker.py      # AirSign-Inference thread
│       │
│       ├── privacy/                     # PURE DOMAIN LOGIC — Zero Qt/CV/Win32 deps
│       │   ├── __init__.py
│       │   ├── face_tracker.py          # Primary user selection, IoU/EMA tracking, extra-face debounce
│       │   ├── gaze_analyzer.py         # Calibration offset, adaptive EMA, hysteresis, timeout
│       │   ├── gesture_analyzer.py      # Open-palm geometry, sensitivity presets, dwell & cooldown
│       │   ├── app_policy.py            # Strict / Excluded / Normal foreground policy evaluator
│       │   ├── risk_scorer.py           # Weighted risk score [0..100], attack/release smoothing
│       │   ├── fsm.py                   # Deterministic PrivacyFSM + manual latch invariant
│       │   └── engine_worker.py         # AirSign-Engine consumer thread & orchestration loop
│       │
│       ├── storage/                     # JSON atomic config + SQLite WAL repo
│       │   ├── __init__.py
│       │   ├── config_store.py          # Atomic read/write/backup/migration for config.json
│       │   ├── schema.py                # SQLite DDL, PRAGMAs, version migrations
│       │   ├── sqlite_repo.py           # Parameterized CRUD, retention, rollups, CSV/JSON export
│       │   └── storage_worker.py        # AirSign-Storage async batch writer thread
│       │
│       ├── windows/                     # PyWin32 / ctypes OS Integration
│       │   ├── __init__.py
│       │   ├── single_instance.py       # Named Mutex + restore existing window signal
│       │   ├── dwm.py                   # Dark mode, rounded corners, Win11 Mica/Acrylic, display affinity
│       │   ├── hotkeys.py               # RegisterHotKey / UnregisterHotKey + key-string parser
│       │   ├── session_monitor.py       # Qt native event filter for WM_HOTKEY, WTS lock/unlock, power
│       │   ├── foreground_app.py        # GetForegroundWindow + QueryFullProcessImageNameW
│       │   ├── workstation.py           # LockWorkStation() wrapper
│       │   └── startup.py               # HKCU Run registry launch-at-sign-in helper
│       │
│       ├── protection/                  # Mitigation Execution Coordinator
│       │   ├── __init__.py
│       │   └── executor.py              # Maps ProtectionCommand -> Overlays / Dimmer / LockWorkStation
│       │
│       ├── ui/                          # PySide6 Presentation Layer
│       │   ├── __init__.py
│       │   ├── bridge.py                # Thread-safe QtSignalBridge (QueuedConnection)
│       │   ├── theme.py                 # Token loader, QSS builder, SVG icon helper
│       │   ├── main_window.py           # Custom title bar, sidebar nav rail, QStackedWidget
│       │   ├── tray.py                  # System tray icon states, context menu, toast notifications
│       │   ├── overlays/
│       │   │   ├── __init__.py
│       │   │   ├── overlay_manager.py   # Multi-monitor QScreen lifecycle & DPI geometry sync
│       │   │   ├── privacy_overlay.py   # Frosted shield fullscreen widget (per-screen)
│       │   │   └── dim_overlay.py       # Adjustable opacity click-through/blocking dimmer
│       │   ├── widgets/
│       │   │   ├── __init__.py
│       │   │   ├── glass_card.py        # Reusable rounded glass card container
│       │   │   ├── status_pill.py       # Semantic icon+text badge pill
│       │   │   ├── risk_gauge.py        # Custom QPainter animated radial arc gauge
│       │   │   ├── toggle_switch.py     # Animated Windows 11 toggle switch
│       │   │   ├── hotkey_edit.py       # Interactive key-combo capture widget
│       │   │   └── live_canvas.py       # Opt-in CV preview painter (boxes, axes, landmarks)
│       │   ├── pages/
│       │   │   ├── __init__.py
│       │   │   ├── dashboard_page.py
│       │   │   ├── live_monitor_page.py
│       │   │   ├── detection_settings_page.py
│       │   │   ├── protection_settings_page.py
│       │   │   ├── gesture_hotkey_page.py
│       │   │   ├── history_page.py
│       │   │   ├── general_settings_page.py
│       │   │   └── about_page.py
│       │   └── wizards/
│       │       ├── __init__.py
│       │       └── onboarding_wizard.py # 4-step first-run setup & calibration wizard
│       │
│       └── app/                         # Composition Root
│           ├── __init__.py
│           ├── bootstrap.py             # Dependency wiring, worker lifecycle, ordered shutdown
│           └── self_test.py             # `--self-test` headless verification for CI/PyInstaller
│
└── tests/
    ├── conftest.py                      # FakeClock, temp dirs, synthetic detections & landmarks
    ├── unit/
    │   ├── test_config_store.py
    │   ├── test_face_tracker.py
    │   ├── test_gaze_analyzer.py
    │   ├── test_pose_math.py
    │   ├── test_gesture_analyzer.py
    │   ├── test_app_policy.py
    │   ├── test_risk_scorer.py
    │   ├── test_fsm.py
    │   └── test_sqlite_repo.py
    ├── integration/
    │   ├── test_frame_slot_backpressure.py
    │   ├── test_worker_shutdown.py
    │   ├── test_camera_reconnect.py
    │   ├── test_config_hot_reload.py
    │   └── test_mediapipe_smoke.py      # Runs offline on real CPU models if present
    └── ui/
        ├── test_main_window_nav.py
        ├── test_live_monitor_gating.py
        ├── test_overlay_manager.py
        └── test_history_pagination.py
```

---

## 2. Runtime User Data Layout (`%LOCALAPPDATA%\AirSign\`)

```text
%LOCALAPPDATA%\AirSign\
├── config.json                          # Active schema-versioned user settings
├── config.json.bak                      # Last known good backup
├── airsign.db                           # SQLite activity & session database
├── airsign.db-wal                       # Write-ahead log (auto-managed)
├── airsign.db-shm                       # Shared memory index (auto-managed)
└── logs/
    ├── airsign.log                      # Active rotating log (max 2 MB)
    └── airsign.log.1..4                 # Rotated archives (max 5 files = 10 MB cap)
```
