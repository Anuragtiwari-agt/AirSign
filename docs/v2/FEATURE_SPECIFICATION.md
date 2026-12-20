# AirSign 2.0 — Detailed Feature Specification & Acceptance Criteria

**Document ID:** AS2-FSP-001  
**Version:** 2.0.0-draft  
**Complexity Scale:** `S` (< 0.5 d), `M` (0.5–1.5 d), `L` (2–3 d), `XL` (3–5 d)

Every feature lists: **Priority**, **Complexity**, **Dependencies**, **Functional Acceptance Criteria (AC)**, **Performance Criteria (PC)**, **Failure Scenarios (FS)**, and **Test Cases (TC)**.

---

## A. Advanced Vision Engine (`VIS2`)

### `VIS2-01` Webcam Discovery & Connection Manager
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `core`, `windows` (PnP/DirectShow)
- **AC:** Lists active UVC cameras with friendly names and indices; skips re-opening active camera index on rescan; supports resolution (`480×360`, `640×480`, `1280×720`) and target FPS (`5–30`); handles camera switch in `≤ 2 s`.
- **PC:** Discovery completes `≤ 1.5 s`; capture loop stays within `±1 fps` of negotiated cap.
- **FS:** Camera unplugged, locked by Teams/Zoom, virtual camera returning blank frames → exponential backoff (`1→2→4→8→15 s`) and emits `CameraStatusEvent(RECONNECTING)`.
- **TC:** `test_camera_discovery_skips_active`, `test_capture_disconnect_recovery`, `test_camera_unavailable_backoff`.

### `VIS2-02` Multi-Face Detection, Entry/Exit & Additional Face Tracking
- **Priority:** P0 · **Complexity:** `L` · **Deps:** `VIS2-01`, `blaze_face_short_range.tflite`
- **AC:** Detects all visible faces with confidence scores; assigns persistent ephemeral track IDs across frames (IoU + centroid matching); emits explicit **`FaceEntered`** and **`FaceExited`** events with duration visible; distinguishes `primary_track` (calibration-anchored) from `additional_tracks[]` (labeled *potential observers*, **never** claimed as proved screen observation). Works safely when uncalibrated (0-face away & 2+ face alerts).
- **PC:** BlazeFace CPU inference `≤ 8 ms` median (`640×480`).
- **FS:** Crowded background / TV poster → filtered via `extra_face_relative_area` (`0.18`) and `min_height` (`0.06`) plus persistence frames (`confirm=3`, `clear=5`).
- **TC:** `test_face_entry_exit_events`, `test_additional_face_track_ids_stable`, `test_uncalibrated_zero_and_multi_face`, `test_tiny_poster_filtered`.

### `VIS2-03` Primary User Calibration & Recalibration
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `VIS2-02`, `VIS2-04`
- **AC:** Multi-sample workflow requiring **exactly 1 face** and valid lighting; stores trimmed-median spatial anchor (`cx, cy, w, h`), baseline `yaw/pitch/roll`, iris H/V ratios, EAR, alignment offset hint, and lighting status; supports one-click recalibration & reset.
- **PC:** Completes in `~3–4 s` (`24` samples @ `6–8 Hz`).
- **FS:** 0 faces, 2+ faces, dark scene, excessive head sway → pauses or fails cleanly with actionable prompt; never saves partial corrupt baseline.
- **TC:** `test_calibration_single_face_only`, `test_calibration_sway_rejected`, `test_recalibration_overwrites_baseline`.

### `VIS2-04` Head Pose, Face Direction, Coarse Gaze, Blink & Eye Closure
- **Priority:** P0 · **Complexity:** `L` · **Deps:** `face_landmarker.task`
- **AC:** Extracts 478 3D landmarks + 4×4 matrix (`solvePnP` fallback); outputs smoothed `yaw/pitch/roll`, coarse face direction, secondary iris H/V offset, per-eye EAR, **blink counter** (blinks/min), and sustained **eye closure** (`eyes_closed_duration_s`). Classifies 7 states: `LOOKING_AT_SCREEN`, `LOOKING_LEFT`, `LOOKING_RIGHT`, `LOOKING_UP`, `LOOKING_DOWN`, `FACE_NOT_VISIBLE`, `UNCERTAIN`. UI explicitly disclaims *"coarse estimate — not exact eye tracking"*.
- **PC:** `FaceLandmarker` tick `≤ 25 ms` p95 on CPU.
- **FS:** Glasses glare or partial occlusion → iris weight gracefully ignored; falls back to head pose or `UNCERTAIN`.
- **TC:** `test_euler_roundtrip`, `test_blink_counted_without_false_away`, `test_eye_closure_detected`, `test_gaze_hysteresis_all_7_states`.

### `VIS2-05` Lighting Analysis & Camera Obstruction Warning
- **Priority:** P0 · **Complexity:** `S` · **Deps:** `VIS2-01`
- **AC:** Evaluates `64×48` grayscale thumbnail for mean luminance, std-dev, p5–p95 contrast; prioritizes `DARK_OR_COVERED` and `OVEREXPOSED` ahead of `FLAT_SIGNAL` (`BUG-007` invariant) and `LOW_CONTRAST`; raises non-intrusive warning after `> 2 s` obstruction.
- **PC:** `≤ 0.2 ms` per frame.
- **FS:** Hardware shutter closed → flags `OBSTRUCTED`, transitions RiskEngine to `DEGRADED_SECURITY` (configurable whether treated as away).
- **TC:** `test_lighting_classification_priority`, `test_obstruction_degrades_security`.

### `VIS2-06` Optional Local Face Re-Identification *(Experimental / Opt-In)*
- **Priority:** P2 · **Complexity:** `XL` · **Deps:** `VIS2-03`, DPAPI (`CryptProtectData`), explicit consent dialog
- **AC:** **Strictly OFF by default.** Requires explicit biometric consent modal explaining local storage & privacy trade-offs. If enabled, stores **one** DPAPI-encrypted compact embedding locally (zero raw images), matches only to reduce primary/bystander track swap risk, and deletes immediately on opt-out or reset.
- **PC:** Run ONLY on track re-acquisition (not every frame!) so steady-state CPU impact ≈ `0%`.
- **FS:** Low lighting / mask / beard change → falls back seamlessly to spatial anchor tracking without locking user out.
- **TC:** `test_reid_disabled_by_default`, `test_reid_delete_on_opt_out`, `test_reid_fallback_to_spatial_anchor`.

---

## B. Intelligent Privacy Engine (`RSK2`)

### `RSK2-01` Multi-Signal Temporal Risk Scoring & Confidence Weighting
- **Priority:** P0 · **Complexity:** `L` · **Deps:** `VIS2-*`, `AppGuard`
- **AC:** Computes normalized `risk_score ∈ [0, 100]` using confidence-weighted signals (`additional_face`, `primary_missing`, `gaze_away`, `eye_closure`, `camera_obstruction`, `gesture_override`), asymmetric attack/release smoothing, temporal accumulation (leaky-integrator), and app-policy multiplier (`m_app`). Full formula in [RISK_ENGINE_DESIGN.md](RISK_ENGINE_DESIGN.md).
- **PC:** Evaluation `< 0.2 ms` per tick (10 Hz engine cadence).
- **FS:** NaN / out-of-bounds inputs clamped safely; zero risk inflation from `UNCERTAIN` degraded frames.
- **TC:** `test_risk_confidence_weighting`, `test_temporal_accumulation_and_decay`, `test_threat_classification_tiers`.

### `RSK2-02` Privacy Levels, Persistence, Auto-Recovery & `DEGRADED_SECURITY`
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `RSK2-01`
- **AC:** Supports sensitivity presets (`Low`, `Balanced`, `High`, `Paranoid`, `Custom`), configurable threat tiers (`NONE`, `ADVISORY`, `ELEVATED`, `HIGH`, `CRITICAL`), manual override latch, anti-loop flapping guard, and dedicated **`DEGRADED_SECURITY`** state when camera/obstruction/model fault weakens monitoring while keeping manual shields functional.
- **PC:** Instant overrides (`hotkey`, `gesture`) transition within `≤ 100 ms`.
- **FS:** Repeated rapid false triggers trip anti-loop cooldown without deadlocking or silently disabling emergency controls.
- **TC:** `test_degraded_security_state_transitions`, `test_manual_override_latch`, `test_loop_guard`.

---

## C. Protection Engine (`PRT2`)

### `PRT2-01` Fullscreen Overlay, Multi-Monitor Sync & Recovery Countdown
- **Priority:** P0 · **Complexity:** `L` · **Deps:** `PySide6`, `QScreen`, `windows.dwm`
- **AC:** Borderless topmost shield on every display (mixed DPI safe, dynamic hot-plug); 3 styles (`Frosted Navy`, `Minimal Dark`, `Opaque Black`); optional discretion toggle hiding trigger reason; displays **Recovery Countdown ring** during `RECOVERY_PENDING` (e.g., `"Resuming in 1.5s..."`) so users see smooth predictable restoration.
- **PC:** Show latency `≤ 150 ms` across 1–3 monitors.
- **FS:** Secondary display unplugged mid-overlay → removes orphaned window cleanly without crash; `show()` idempotent to avoid CPU/log churn.
- **TC:** `test_multi_monitor_overlay_sync`, `test_recovery_countdown_display`, `test_overlay_idempotent_show`.

### `PRT2-02` Screen Dimming, Emergency Lock & Opt-In Workstation Lock
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `PRT2-01`, `windows.lock`
- **AC:** Dedicated translucent dim overlay (`15%–95%`, click-through on `ADVISORY`/`ELEVATED`); `LockWorkStation()` always allowed for manual emergency lock; *automatic* OS lock blocked unless explicitly enabled (`allow_auto_os_lock=True`).
- **PC:** Dim update `≤ 16 ms`.
- **FS:** `LockWorkStation()` fails → falls back cleanly to fullscreen overlay and logs `PROTECTION_FAILURE`.
- **TC:** `test_auto_lock_safety_gate`, `test_lock_failure_fallback_to_overlay`.

### `PRT2-03` Application-Specific Privacy Policies (`App Guard`)
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `windows.foreground`
- **AC:** Per-app policy rules (`ALWAYS`, `STRICT`, `EXCLUDE`, `CUSTOM_PROFILE`) keyed by executable basename (e.g., `keepassxc.exe`, `zoom.exe`, `powerpnt.exe`). Safely applies global overlay/dim/profile override — **never** claims universal third-party app blurring or DLL injection.
- **PC:** Foreground poll `≤ 2 Hz` (`< 0.1 ms`).
- **FS:** Protected process elevated/inaccessible → degrades to `UNKNOWN_PROCESS` / `NORMAL` policy safely.
- **TC:** `test_app_guard_rule_precedence`, `test_app_guard_excluded_suspends_visual_only`.

---

## D. Gesture System (`GST2`)

### `GST2-01` Five-Gesture Library & Studio Configuration
- **Priority:** P0 (`Open Palm`, `Two Fingers`, `Thumbs Up`, `Closed Fist`), P1 (`Hand Wave`) · **Complexity:** `L` · **Deps:** `hand_landmarker.task`
- **AC:**
  1. **Open Palm** (default: *Instant Privacy Overlay*) — 5 extended fingers, spread, upright.
  2. **Two Fingers / Victory** (default: *Toggle Screen Dim*) — index + middle extended, ring/pinky curled.
  3. **Thumbs Up** (default: *Safe Recover / Dismiss unlatched shield when no extra face*) — thumb extended up, 4 fingers curled.
  4. **Closed Fist** (default: *Emergency Manual Lock / Pause* — configurable!) — all 4 fingers + thumb tightly curled.
  5. **Hand Wave** (default: *Dismiss Advisory / Toggle Pause*) — oscillating wrist X-velocity crossing `≥ 3` direction reversals within `1.2 s`.
  - Every gesture supports independent **enable toggle, action mapping, dwell duration, sensitivity, cooldown**, live **Gesture Studio preview**, and manual override.
- **PC:** `HandLandmarker` throttled to `5–8 Hz` (Balanced/Perf), skipped when disabled or during `LOCKED`.
- **FS:** Typing, face scratching, casual waving → rejected by scale gate (`min_palm_ratio`), uprightness, finger spread, and edge-triggered cooldown.
- **TC:** `test_all_5_gestures_positive_and_negative`, `test_thumbs_up_blocked_when_extra_face_present`, `test_wave_temporal_reversals`.

---

## E. Smart Automation (`AUT2`)

### `AUT2-01` Modes & Custom Profiles
- **Priority:** P0 (`Work`, `Meeting`, `Strict`), P1 (`Presentation`, `Maximum Privacy`, `Custom`) · **Complexity:** `M` · **Deps:** `RSK2-02`, `config_store`
- **AC:** One-click profile switching atomically updates weights, thresholds, FPS cap, gesture map, and action matrix without restarting workers.
  - `Work`: Balanced defaults, dim on gaze-away, overlay on extra face.
  - `Meeting`: Auto-excludes conferencing apps or drops visual alerts to `NOTIFY` only.
  - `Strict`: Fast extra-face trigger, short absence grace (`0.8 s`), higher overlay opacity.
  - `Presentation`: External-display aware; keeps manual lock/panic active while suppressing auto-overlay on projector screen unless explicitly armed.
  - `Maximum Privacy`: Aggressive thresholds, `Opaque Black` overlay, opt-in faster auto-lock, hand gestures armed.
  - `Custom`: User-named saved snapshots.
- **TC:** `test_profile_atomic_switch`, `test_custom_profile_crud_persistence`.

### `AUT2-02` Idle Protection, Scheduled Monitoring & External Display Detection
- **Priority:** P0 (`Idle`), P1 (`Schedule`, `External Display`) · **Complexity:** `M` · **Deps:** `windows.idle`, `QGuiApplication.screens()`
- **AC:**
  - **Idle Protection:** Uses documented `GetLastInputInfo` to detect keyboard/mouse inactivity (`configurable 1–30 min`) and optionally trigger dim/overlay/lock.
  - **Scheduled Monitoring:** Cron-like weekday + time-window rules (e.g., Mon–Fri `09:00–18:00` auto-arm `Work`, evenings `PAUSED`).
  - **External Display Detection:** Detects display connect/disconnect; can auto-switch mode (e.g., to `Presentation` or `Strict`) with toast prompt.
- **TC:** `test_idle_protection_timeout`, `test_schedule_window_evaluation`, `test_external_display_rule_trigger`.

### `AUT2-03` Quick Shield Floating Widget
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `PySide6`, `controller`
- **AC:** Compact, draggable, always-on-top translucent pill (`180×44 px`, snap-to-edge, configurable opacity, optional click-hide) displaying live state dot, risk number, **Protect Now** icon button, **Pause**, and **Mode** quick switcher. Never captures focus unnecessarily (`WA_ShowWithoutActivating`).
- **TC:** `test_quick_shield_syncs_state_and_actions`, `test_quick_shield_persists_position`.

---

## F. Analytics & Performance (`ANL2`)

### `ANL2-01` Daily Stats, Timeline & Performance Graphs
- **Priority:** P1 · **Complexity:** `L` · **Deps:** `sqlite_repo v2`, `QPainter` lightweight chart widgets (zero heavy webview/matplotlib runtime UI!)
- **AC:** Tracks & renders real data: daily protection counts, total monitoring duration, activation breakdown by threat reason, detection confidence histogram/mean, live rolling **CPU %, RAM MB, inference latency (ms), and camera FPS charts** (60-sample ring buffer).
- **PC:** Chart redraw `≤ 1 Hz` (`< 2 ms` paint time).
- **FS:** Empty DB → clean zero-data empty state; never crashes on division-by-zero.
- **TC:** `test_daily_rollup_aggregation`, `test_perf_ring_buffer_stats`.

---

## G. Privacy Center (`PRV2`)

### `PRV2-01` Live Transparency Dashboard & Self-Audit
- **Priority:** P0 · **Complexity:** `M` · **Deps:** `storage`, `model_loader`, `psutil`
- **AC:** Displays live webcam access status (LED active / paused / disconnected), processing mode badge (`LOCAL CPU`), storage usage breakdown (`config.json`, `airsign.db`, `logs/`), data retention slider, **Clear Event History**, **Run Privacy Self-Audit** button (scans `%LOCALAPPDATA%\AirSign` for media files, checks active sockets via `psutil.net_connections()`, verifies model SHA-256 hashes, reports `PASS`/`WARN`), and explicit no-frame-storage / no-cloud guarantees.
- **TC:** `test_privacy_self_audit_passes_clean_env`, `test_privacy_audit_flags_stray_media`.
