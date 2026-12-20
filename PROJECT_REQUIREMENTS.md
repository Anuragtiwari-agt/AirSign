# AirSign — Project Requirements Specification

**Document ID:** AIRSIGN-PRD-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval  
**Target Platform:** Windows 10 (22H2+) / Windows 11 (x64)  
**Tagline:** *Webcam Gaze & Gesture Anti-Shoulder-Surfing Shield*

---

## 1. Executive Summary

AirSign is a 100% offline, CPU-first Windows desktop privacy application that protects sensitive on-screen information from visual eavesdropping (*shoulder surfing*) and unattended-device exposure. Using a standard webcam and local MediaPipe computer vision models, AirSign continuously monitors for:

1. **Additional person presence** (shoulder surfer entering the camera's field of view).
2. **Primary user absence** (primary user leaves or face disappears beyond a grace window).
3. **Gaze / head-pose aversion** (primary user looks away left, right, up, or down beyond a configurable attention timeout).
4. **Deliberate hand gesture commands** (e.g., open-palm stop gesture for instant privacy activation).

When a privacy threat crosses a configurable risk threshold and debounce duration, AirSign triggers graduated local protection actions—fullscreen privacy overlay, multi-monitor screen dimming, protected-app focus/shielding, or Windows workstation locking—without ever recording, storing, or transmitting camera frames.

---

## 2. Goals & Non-Goals

### 2.1 Primary Goals
- **Offline-first privacy by design:** Zero network calls required after installation and local model bundle placement.
- **CPU-only real-time operation:** Sustain low CPU utilization on typical laptop hardware (target ≤ 15% average on a 4-core/8-thread modern mobile CPU in Balanced mode; ≤ 8% in Eco mode) with no GPU requirement.
- **Low false-positive rate:** Combine temporal smoothing, hysteresis, dwell timers, primary-user tracking, and weighted threat scoring so normal blinks, brief glances, posture shifts, or lighting flicker do not trigger disruptive locks.
- **Polished Windows 11 desktop experience:** Dark glassmorphism UI, non-blocking live monitor, system tray daemon operation, global hotkeys, and predictable recovery.
- **Honest Windows OS integration:** Rely only on documented Win32/DWM/Qt APIs and explicitly disclose limitations (e.g., Secure Desktop / UAC, exclusive-fullscreen games, DRM overlays, third-party app internals).

### 2.2 Explicit Non-Goals (Out of Scope for v1.0)
- **Biometric facial recognition / identity enrollment:** AirSign tracks the *active session's primary user* by spatial/geometric continuity (bounding box area, centrality, IoU/centroid tracking), NOT by storing facial identity embeddings for authentication.
- **Cloud telemetry, crash reporting, or remote alerting:** No data leaves the device.
- **Cross-platform support (macOS/Linux):** v1.0 targets Windows x64 exclusively.
- **Recording or saving webcam video/snapshots:** Raw frames exist strictly in volatile RAM and are overwritten on every capture cycle.
- **Bypassing Windows lock screen / Secure Desktop:** AirSign invokes `LockWorkStation` cleanly and never attempts to hook `winlogon.exe`, capture UAC prompts, or manipulate arbitrary third-party window internals via DLL injection.
- **Anti-tamper / enterprise MDM hardening:** v1.0 is a local user-space defensive utility, not a kernel driver or enterprise DLP agent.

---

## 3. Target Users & Operating Environments

| Persona | Primary Use Case | Key Priorities |
| --- | --- | --- |
| **Remote / Hybrid Professional** | Working in cafés, airports, trains, co-working spaces | Fast shoulder-surfer detection, zero-lag privacy overlay, quiet tray mode |
| **Software Engineer / Security Analyst** | Handling secrets, terminals, dashboards in shared offices | Instant palm gesture shield, global panic hotkey, protected-app awareness |
| **Student / Researcher** | Laptops in libraries and lecture halls | Low battery/CPU drain, absence auto-lock, distraction/gaze-away dimming |
| **Privacy-Conscious Consumer** | Home/shared living spaces | Simple onboarding, transparent local-only processing, clear controls |

### Hardware & OS Baseline
- **OS:** Windows 11 (22H2–24H2) primary; Windows 10 (22H2 x64) supported with graceful fallback for DWM backdrop materials.
- **CPU:** 64-bit x86_64, AVX2 recommended, minimum 4 logical cores (no discrete GPU or NPU required).
- **RAM:** 4 GB minimum system RAM (AirSign target budget: ≤ 350 MB RSS idle/active).
- **Camera:** Standard UVC webcam (640×480 @ 15–30 fps minimum; 720p supported via downscaling before inference).
- **Displays:** Single-monitor and multi-monitor (mixed DPI / negative virtual coordinates supported).

---

## 4. Prioritization Framework

- **MVP (P0 — Must Have for v0.5):** Core offline pipeline, single/multi-face primary tracking, basic head-pose gaze estimation, palm gesture trigger, privacy overlay + screen dim + `LockWorkStation`, system tray, global hotkeys, Dashboard, Live Monitor, core Settings, JSON config, SQLite event log.
- **v1.0 (P1 — Release Target):** Multi-monitor overlay consistency, adaptive FPS/power modes, protected-application foreground awareness, full 8-page glassmorphism UI, Activity History filtering/export, calibration wizard, Windows startup registration, PyInstaller packaging + verification.
- **Post-v1.0 (P2 — Future):** Additional gestures (e.g., pinch-to-dim, thumbs-up unlock confirm), multi-camera auto-switching, ambient light auto-thresholding, signed MSIX/Inno installer with auto-update option.

---

## 5. Functional Requirements & Acceptance Criteria

### Module A — Camera Management (`CAM`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `CAM-01` | P0 | Enumerate available local webcams with human-readable device names and indices. | Discovers ≥ 1 UVC camera using Win32/DirectShow enumeration (avoiding blind slow OpenCV probing where possible) within ≤ 1.5 s; gracefully shows empty state if none found. |
| `CAM-02` | P0 | Allow user to select camera device, preferred capture resolution (640×480 default), and target FPS cap (10/15/20/30 fps). | Switching cameras stops the previous worker cleanly within ≤ 2 s, releases the device handle, and starts streaming from the newly selected device without UI freeze. |
| `CAM-03` | P0 | Manage camera lifecycle states (`DISCONNECTED`, `CONNECTING`, `ACTIVE`, `RECONNECTING`, `ERROR`, `PAUSED`). | Handles unplugging, USB suspend, or exclusive lock by another app (e.g., Teams/Zoom) without crashing; retries with exponential backoff (1 s → 2 s → 4 s → 8 s → 15 s cap). |
| `CAM-04` | P0 | Provide bounded, latest-frame-only capture buffer (drop-oldest policy). | Under CPU saturation, inference always processes the most recent frame; memory remains flat (max queue size = 1–2 frames). |
| `CAM-05` | P0 | Pause camera capture on Windows session lock, sleep/suspend, or user pause toggle. | Camera LED turns off within ≤ 1 s after pause/lock event; resumes automatically on unlock if configured. |
| `CAM-06` | P1 | Expose basic frame diagnostics (actual FPS, resolution, mean luminance, blur/obstruction indicator). | Live Monitor displays live FPS and flags dark/covered camera (`luminance < 12` for > 2 s) as `LOW_LIGHT` / `OBSTRUCTED` rather than falsely claiming absence without notice. |

---

### Module B — Face Detection & Primary User Tracking (`FACE`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `FACE-01` | P0 | Detect all visible faces in frame using MediaPipe `FaceDetector` (`blaze_face_short_range.task`, CPU delegate). | Detects frontal and moderately angled faces (±45° yaw) with configurable minimum detection confidence (`0.40–0.90`, default `0.60`). |
| `FACE-02` | P0 | Assign and maintain a stable `primary_user` track across frames without biometric enrollment. | Ranks candidates using weighted score: track continuity (IoU/centroid proximity) + largest bounding box area + proximity to screen center; avoids flapping between primary and bystander when bystander passes behind. |
| `FACE-03` | P0 | Flag additional faces (`EXTRA_FACE_DETECTED`) distinct from the primary user. | Filters tiny/distant false boxes using configurable minimum relative face area ratio (default `>= 25%` of primary face area OR `>= 3%` of frame height) and persistence frames (`N` consecutive frames). |
| `FACE-04` | P0 | Handle temporary face loss (`FACE_LOST_GRACE`) via configurable disappearance timeout. | Brief occlusion (< grace period, default `1.5 s`, range `0.5–10 s`) transitions to `GRACE` and does not emit an `ABSENCE_CONFIRMED` threat. |
| `FACE-05` | P1 | Support optional manual "Re-acquire Primary User" action / recalibration. | Clicking recalibrate resets track state and locks onto the largest centered face over the next 15 valid frames. |

---

### Module C — Gaze & Head-Pose Estimation (`GAZE`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `GAZE-01` | P0 | Run MediaPipe `FaceLandmarker` (`face_landmarker.task`, CPU delegate) on the active frame/primary face ROI to extract 478 3D landmarks and facial transformation matrix. | Produces smooth `yaw`, `pitch`, `roll` angles (degrees) and optional iris-offset ratio when primary face is present and unoccluded. |
| `GAZE-02` | P0 | Classify gaze direction as `CENTER`, `LEFT`, `RIGHT`, `UP`, `DOWN`, or `UNKNOWN`. | Uses neutral calibration offset + asymmetric/independent yaw & pitch thresholds (default: `|yaw| > 28°`, `pitch < -20°` down, `pitch > +22°` up) relative to user baseline. |
| `GAZE-03` | P0 | Apply exponential moving average (EMA) / One-Euro filtering and hysteresis. | Single-frame spikes, blinks, or micro-saccades do not change classification state. Return-to-center requires crossing a smaller hysteresis threshold (e.g., `4°` inside trigger angle). |
| `GAZE-04` | P0 | Enforce configurable attention-away timeout (`GAZE_AWAY_TIMEOUT`). | Gaze must remain outside `CENTER` continuously for `>= timeout` (default `3.0 s`, range `0.5–15.0 s`) before contributing full `GAZE_AWAY` risk. |
| `GAZE-05` | P1 | Provide 3-second "Look at Screen" neutral baseline calibration. | Accounts for off-center laptop webcams (e.g., side-mounted or low-chin webcams) by storing `baseline_yaw`, `baseline_pitch`, `baseline_roll` in JSON config. |
| `GAZE-06` | P2 | Combine iris horizontal/vertical ratio with head pose for subtler glance detection. | Off-by-default toggle for users wanting stricter screen-attention enforcement; clearly warns of higher false-positive rate on glasses/low light. |

> **Technical Honesty Note:** Standard consumer 640×480 webcams cannot perform medical-grade eye-tracking across a 27″ monitor at 70 cm. AirSign's primary reliable signal is **3D head pose** (from `FaceLandmarker` transformation matrix + `solvePnP` fallback), with iris ratio serving strictly as a secondary weighted refinement.

---

### Module D — Hand Gesture Detection (`GEST`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `GEST-01` | P0 | Detect intentional **Open Palm (Stop)** gesture using MediaPipe `HandLandmarker` (`hand_landmarker.task`, CPU delegate) to trigger instant privacy protection. | Recognizes upright, camera-facing open palm (all 5 fingers extended, palm normal facing camera, minimum hand bbox height ratio) held for configurable dwell time (default `0.45 s`, range `0.2–1.5 s`). |
| `GEST-02` | P0 | Gate gesture inference cleanly to save CPU and reduce false triggers. | Configurable modes: `Always On` (throttled to e.g. 5–8 Hz), `Triggered Only` (runs when hand motion/presence needed or user enables), or `Disabled`. |
| `GEST-03` | P0 | Enforce post-trigger cooldown timer (`2.0 s` default, range `1.0–10.0 s`) and accidental-trigger filtering. | Typing, scratching face, stretching, or waving briefly does not trigger. Firing once prevents repeated re-triggers until hand drops or cooldown expires. |
| `GEST-04` | P1 | Configurable sensitivity presets (`Low`, `Medium`, `High`) and action mapping (e.g., Open Palm → Overlay, Dim, or Lock). | Presets adjust hand confidence, finger extension angle tolerances, minimum hand scale, and dwell time coherently. |
| `GEST-05` | P2 | Optional second gesture (e.g., Closed Fist or Victory/Two-Finger) to dismiss an active soft overlay *only* when no extra face is present. | Never overrides Windows Lock Screen; blocked whenever `EXTRA_FACE_DETECTED` is active. |

---

### Module E — Privacy Engine & Risk Assessment (`PRIV`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `PRIV-01` | P0 | Maintain a deterministic Finite State Machine (FSM): `DISABLED`, `DISARMED_PAUSE`, `MONITORING`, `WARNING`, `PROTECTED`, `LOCKING`, `LOCKED`, `ERROR`. | Every transition is logged with timestamp, trigger reason, previous state, new state, and risk score; invalid transitions are impossible by construction. |
| `PRIV-02` | P0 | Fuse signals from Face, Gaze, Gesture, App Policy, and Hotkey modules into a normalized `risk_score ∈ [0, 100]` using configurable weights and temporal decay. | Produces smooth score rise on sustained threats and controlled decay on recovery; exact formula documented in `TECHNICAL_DESIGN.md`. |
| `PRIV-03` | P0 | Provide **Instant Override** paths for critical events. | Emergency hotkey and confirmed Open Palm gesture bypass gradual scoring and enter `PROTECTED` / `LOCKING` within ≤ 250 ms. Multi-face can optionally be set to Instant or Debounced. |
| `PRIV-04` | P0 | Implement hysteresis and minimum protection hold duration (`min_hold_s`, default `2.0 s`). | Once protected, AirSign remains protected for at least `min_hold_s` and requires `clear_hold_s` (default `1.5 s`) of safe signals before auto-restoring (if auto-restore is enabled). |
| `PRIV-05` | P1 | Support Sensitivity Profiles (`Relaxed`, `Balanced`, `Strict`, `Custom`). | Switching profiles atomically updates weights, thresholds, dwell timers, and inference FPS cap without restarting the app. |
| `PRIV-06` | P1 | Apply **Protected App Policy**: evaluate active foreground window process/title against user rules. | Supports modes: `Always Protect`, `Only When Protected App Active`, and `Pause on Excluded Apps` (e.g., video calls / fullscreen presentations). Uses documented `GetForegroundWindow` + process name API only. |

---

### Module F — Protection Engine (`PROT`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `PROT-01` | P0 | **Fullscreen Privacy Overlay:** Frameless, always-on-top, multi-monitor covering Qt window with frosted dark shield, subtle status message, threat reason badge, and unlock control. | Covers all connected monitors including mixed DPI scaling and taskbar regions within ≤ 150 ms of activation; optional blur/backdrop snapshot **not** captured via hidden screen scraping by default (solid opaque dark frosted shield guarantees no content leakage). |
| `PROT-02` | P0 | **Screen Dimming:** Adjustable translucent dark overlay across all monitors (20%–95% opacity). | Smooth animated transition (≤ 200 ms); supports click-through during soft warning dim OR blocking during hard protection. Does *not* rely on fragile DDC/CI monitor brightness APIs for core dimming. |
| `PROT-03` | P0 | **Windows Workstation Lock:** Invoke Win32 `LockWorkStation()`. | Immediately locks Windows session, pauses camera worker, records event in SQLite before/after invocation, and transitions FSM to `LOCKED`. |
| `PROT-04` | P0 | **Emergency Manual Lock & Quick Dismiss:** Triggerable via global hotkey, tray menu, Dashboard button, or overlay button. | Manual lock hotkey works even when AirSign UI is minimized to tray or another app has focus. Soft overlay dismissal optionally requires configured hotkey or click (never auto-dismisses when manually locked). |
| `PROT-05` | P1 | **Graduated Response Mapping:** Map `WARNING`, `EXTRA_FACE`, `USER_AWAY`, `GAZE_AWAY`, and `PALM_GESTURE` to independent configurable actions (`Notify Only`, `Dim Screen`, `Privacy Overlay`, `Lock Windows`). | Users can e.g. dim on gaze-away, overlay on extra face, and lock on extended absence or palm gesture. |
| `PROT-06` | P1 | **Anti-Capture Flag on Overlay:** Apply `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` on Windows 10 2004+ / 11 where appropriate (configurable, optional). | Documented cleanly; used only on AirSign's own windows so screen-sharing captures do not record misleading UI internals if enabled. Note: Never applied to third-party windows. |

---

### Module G — Desktop UI (`UI`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `UI-01` | P0 | Navigation shell with 8 dedicated pages: **Dashboard**, **Live Monitor**, **Detection Settings**, **Protection Settings**, **Gesture & Hotkey Settings**, **Activity History**, **General Settings**, **About**. | Smooth page transitions (< 150 ms), responsive layout from `1080×700` to 4K scaled displays, consistent dark glassmorphism theme. |
| `UI-02` | P0 | Dashboard showing real-time shield status, risk gauge, active threat pill, camera health, CPU/FPS telemetry, quick action buttons (`Arm/Pause`, `Protect Now`, `Lock Now`), and recent events. | Updates at ≤ 10 Hz UI throttle without flicker or blocking. |
| `UI-03` | P0 | Live Monitor showing opt-in local webcam preview with toggleable CV overlays (primary face box, extra face alert box, 3D head-pose triad/axes, gaze vector, hand landmarks, ROI guide). | Preview completely stops rendering and drops GUI frame copy when user leaves Live Monitor tab or minimizes window (saves CPU!). |
| `UI-04` | P0 | Settings pages with instant validation, dirty-state/save indicators, Reset-to-Default per section, and inline tooltips explaining privacy/CPU trade-offs. | No setting change crashes the running pipeline; invalid hotkey collisions show immediate inline error. |
| `UI-05` | P1 | Activity History table with search, event type filter, date range filter, severity badge, summary stats, CSV/JSON metadata export (never images), and "Clear History" confirmation. | Handles 10,000+ rows smoothly with pagination/virtualization. |
| `UI-06` | P1 | First-run Onboarding / Setup Wizard (Privacy Pledge → Camera Check → Quick Gaze Calibration → Hotkey Check → Done). | Completed in < 60 s; skippable and re-runnable from General Settings. |

---

### Module H — Background Services & Windows Integration (`SYS`)

| ID | Priority | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| `SYS-01` | P0 | **System Tray Daemon:** Persistent tray icon reflecting state color (Green = Armed/Safe, Amber = Warning, Red = Protected/Threat, Grey = Paused/Error) with quick menu. | Closing the main window minimizes to tray (configurable) without stopping protection; explicit `Quit` cleanly releases camera, unregisters hotkeys, and joins worker threads within ≤ 3 s. |
| `SYS-02` | P0 | **Global Hotkeys:** Win32 `RegisterHotKey` for Panic Protect/Overlay, Manual Windows Lock, Pause/Resume Monitoring, and Dismiss Soft Overlay. | Works system-wide while minimized; handles already-registered hotkey conflicts gracefully with user notification. |
| `SYS-03` | P0 | **Background Worker Architecture:** Dedicated threads for Capture, CV Inference, and Controller/IO; Qt main thread strictly for UI & overlay presentation. | Zero CV inference or blocking Win32/SQLite writes occur on the UI thread; UI responsiveness remains < 16 ms frame budget during active CV load. |
| `SYS-04` | P1 | **Native Windows Notifications:** Non-intrusive toast/tray balloon notifications for threat warnings, camera disconnect, hotkey conflict, and pause/resume. | Rate-limited (max 1 notification per event type per 10 s); configurable quiet/DND mode. |
| `SYS-05` | P1 | **Single-Instance Guard & Launch at Sign-in:** Named Win32 Mutex prevents duplicate AirSign instances; optional HKCU `Run` registry entry for startup minimized to tray. | Launching a second executable brings the existing window to front instead of failing on camera lock. |
| `SYS-06` | P0 | **Graceful Configuration & Crash Safety:** Atomic JSON config writes (`tmp` + `fsync` + `os.replace`) with schema version + backup `.bak` recovery. | Corrupt config file never prevents startup; AirSign falls back to `.bak` or defaults and alerts the user. |

---

## 6. Non-Functional Requirements (NFRs)

| Category | Metric / Target | Measurement Method |
| --- | --- | --- |
| **Latency (Extra Face → Overlay)** | ≤ 450 ms (p95, excluding user-configured dwell delay) | Synthetic timestamped frame injection benchmark |
| **Latency (Hotkey → Overlay)** | ≤ 100 ms (p95) | Win32 message → `show()` paint timing |
| **Latency (Palm Gesture → Overlay)** | ≤ 250 ms post-dwell completion | Recorded landmark sequence playback test |
| **CPU Usage (Balanced: 15 fps, 640×480)** | ≤ 15% avg across 8 logical cores | `psutil` 5-minute soak test on mid-range laptop |
| **CPU Usage (Eco: 10 fps, 480×360, gated hands)** | ≤ 8% avg across 8 logical cores | `psutil` 5-minute soak test |
| **Memory Footprint (RSS)** | ≤ 350 MB steady-state; 0 MB/hr leak | 2-hour soak test sampling RSS every 60 s |
| **Startup Time (Warm, `onedir` bundle)** | ≤ 3.5 s to tray icon ready | End-to-end process launch timing |
| **Reliability** | 0 unhandled crashes over 8-hour continuous run | Automated soak + disconnect/sleep stress tests |
| **Offline Operation** | 0 outbound network sockets opened | Windows Firewall / `netstat` verification |
| **Accessibility** | High contrast ratios (≥ 4.5:1 body text), keyboard navigation, tooltip labels | UI specification audit |

---

## 7. Known Technical Limitations & Assumptions

1. **No Universal App Control API:** AirSign cannot reliably force arbitrary third-party apps (Electron apps, games, PDF readers, UWP apps) to blur specific tabs or close documents via a universal API. Protection uses OS-level overlays, dimming, and workstation locking.
2. **Secure Desktop / UAC / Lock Screen:** Windows isolates UAC prompts and `winlogon` on the Secure Desktop; user-mode apps cannot draw over them or receive global hotkeys there.
3. **Exclusive Fullscreen / Hardware Overlay Content:** Certain DirectX/Vulkan exclusive-fullscreen games or protected DRM playback surfaces may bypass or appear above standard topmost Qt overlays. Borderless windowed apps are covered normally.
4. **Webcam Hardware Constraints:** Low light, strong backlighting, IR-only Windows Hello cameras, wide-angle distortion, camera privacy shutters, or exclusive camera ownership by conferencing apps degrade or block detection.
5. **Head Pose ≠ True Eye-Gaze Tracking:** On standard 480p/720p RGB webcams, iris-level precision is limited (~5–10° error). Head orientation is the dependable signal; subtle side-eye glances without head turn cannot be guaranteed.
6. **Multi-User Seating Proximity:** If a bystander sits *closer* to the camera and directly centered in front of the user, geometric primary-user heuristics can swap tracks without biometric identity matching. AirSign mitigates this via threat alerting on *any* 2+ simultaneous faces rather than relying purely on identity.
7. **Thermal & Battery Impact:** Continuous webcam + CPU CV inference will consume additional laptop battery (typically 1.5–4 W extra depending on laptop generation and FPS mode). Eco mode and power-plan-aware throttling (optional AC/battery profiles) mitigate this.
8. **PySide6 + OpenCV Qt Plugin Conflict:** Standard `opencv-python` ships Qt plugins on Linux; on Windows it is generally safer, and `opencv-python-headless` completely eliminates bundled Qt/GUI conflicts since PySide6 handles all windows and previews.

---

## 8. Key Risks Summary

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| MediaPipe `.task` model loading fails inside PyInstaller bundle | High | High | Use `--onedir`, explicit resource path resolver (`sys._MEIPASS`), smoke-test packaged binary early in Phase 2. |
| False-positive locks annoy users and cause app abandonment | High | High | Conservative defaults (dim/overlay before lock), EMA smoothing, hysteresis, dwell timers, calibration wizard, easy Pause hotkey. |
| Webcam busy with Teams/Zoom/Meet | Medium | Medium | Detect open failure cleanly, show non-intrusive status badge, retry backoff, offer `Pause during calls` process list. |
| Multi-monitor DPI mismatch clips privacy overlay | Medium | High | Enumerate `QGuiApplication.screens()` dynamically on `screenAdded/Removed/geometryChanged`, create one frameless overlay widget per `QScreen` using physical/logical geometry properly. |
| High CPU usage drains laptop battery | Medium | Medium | Adaptive frame scheduler (run `FaceLandmarker` and `HandLandmarker` on independent lower cadences, ROI cropping where beneficial, Eco/Battery profile). |
| OpenCV/MediaPipe thread shutdown deadlock on app exit | Medium | High | Explicit `threading.Event` stop flags, short queue timeouts, ordered shutdown sequence (hotkeys → inference → capture → DB → UI). |
