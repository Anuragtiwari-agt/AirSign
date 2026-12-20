# AirSign — Technical Design Specification

**Document ID:** AIRSIGN-TDS-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Computer Vision Pipeline & CPU Budgeting

### 1.1 MediaPipe Task Models (Local CPU Bundles)

All models are bundled offline under `assets/models/` and loaded with `BaseOptions(model_asset_buffer=bytes, delegate=Delegate.CPU)` (using `model_asset_buffer` rather than `model_asset_path` avoids known MediaPipe Windows path-encoding bugs when usernames contain spaces or non-ASCII characters!).

| Model File | Task API | Approximate Size | Purpose | Target Running Mode |
| --- | --- | --- | --- | --- |
| `blaze_face_short_range.task` | `FaceDetector` | ~230 KB | Fast multi-face detection (primary + shoulder surfers) | `VIDEO` |
| `face_landmarker.task` | `FaceLandmarker` | ~3.7 MB | 478 3D landmarks + `facial_transformation_matrixes` for head pose (+ optional iris ratio) | `VIDEO` |
| `hand_landmarker.task` | `HandLandmarker` | ~7.5 MB | 21 3D hand landmarks for open-palm privacy gesture | `VIDEO` |

> **Critical Windows Implementation Detail:** MediaPipe C++ file loader can fail silently on Windows paths with spaces or Unicode characters (e.g., `C:\Users\ANURAG TIWARI\...`). Reading the `.task` file in Python with `Path.read_bytes()` and passing `model_asset_buffer=data` completely bypasses that bug.

### 1.2 Multi-Rate Inference Scheduler (CPU Control)

Running all 3 models on every 30 fps frame wastes CPU and drains battery. AirSign uses a **single inference thread with independent per-model target intervals**:

| Power Profile | Capture Res / FPS | `FaceDetector` Rate | `FaceLandmarker` Rate | `HandLandmarker` Rate | Est. CPU Load (8-thread laptop) |
| --- | --- | --- | --- | --- | --- |
| **Eco (Battery)** | 480×360 @ 10 fps | 5 Hz | 3 Hz | 2 Hz (or Off) | ~5–8% |
| **Balanced (Default)** | 640×480 @ 15 fps | 10 Hz | 6 Hz | 5 Hz | ~10–15% |
| **Performance** | 640×480 @ 24 fps | 15 Hz | 12 Hz | 8 Hz | ~18–26% |
| **Protected Recovery** | 480×360 @ 8 fps | 4 Hz | 0 Hz (skipped!) | 0 Hz (unless unlock gesture enabled) | ~3–5% |

**Additional CPU Optimizations:**
1. **Single RGB Conversion:** Convert BGR → RGB once per pulled frame (`cv2.cvtColor`), wrap once in `mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_contiguous)`.
2. **Adaptive Hand Gating:** Skip `HandLandmarker` automatically during `PROTECTED` (unless unlock gesture enabled) and allow users to disable gestures entirely.
3. **ROI Optimization for Landmarker (Optional v1.0):** If only 1 face is present, `FaceLandmarker` can run on a padded bounding box (1.6× primary bbox) when fast enough, falling back to full frame if lost. *(Note: Benchmark ROI crop overhead vs full 640×480 frame on target CPU during Phase 2—sometimes `FaceLandmarker` internal crop is already fast and avoids coordinate re-mapping.)*
4. **Skip Identical Frames:** Compare monotonic sequence ID `seq`; never run inference twice on the same captured frame.
5. **Pre-allocated Downscale Buffers:** Reuse frame conversion buffer where safe to minimize GC churn.
6. **Monotonic Timestamps:** MediaPipe `VIDEO` mode requires strictly increasing integer millisecond timestamps (`ts_ms > last_ts_ms`). Enforce `ts_ms = max(int(ts_mono * 1000), last_ts_ms + 1)`.

---

## 2. Camera Capture & Frame Quality Design

### 2.1 Windows Camera Enumeration
OpenCV alone does not expose friendly camera names (only integer indices `0, 1, 2...`). AirSign uses a two-step strategy:
1. Primary enumeration via Windows DirectShow / COM device list (e.g., `pygrabber` OR lightweight ctypes/WMI/Media Foundation helper — preferring `DirectShow` via a minimal self-contained adapter so we avoid heavy external dependencies; verify availability in Phase 2).
2. Map index order with `cv2.VideoCapture(idx, cv2.CAP_DSHOW)` fallback to `cv2.CAP_MSMF` if DirectShow fails to negotiate format.
3. Set camera hints immediately after open:
   - `cv2.CAP_PROP_BUFFERSIZE = 1` (reduces driver queue lag)
   - `cv2.CAP_PROP_FRAME_WIDTH`, `cv2.CAP_PROP_FRAME_HEIGHT`, `cv2.CAP_PROP_FPS`
   - Read back *actual* negotiated properties; log differences without crashing.

### 2.2 Frame Quality & Obstruction Checks
Executed cheaply on grayscale downsampled `64×48` thumb (~0.05 ms CPU):
- `mean_luminance = float(thumb.mean())`
  - `< 12.0` sustained > 2.0 s → `frame_quality = DARK_OR_COVERED` (prevents assuming user left if webcam shutter is slid closed; notifies user instead or follows user's policy setting `treat_covered_as_away: bool`).
  - `> 245.0` → `OVEREXPOSED`.
- `variance = float(thumb.var())`
  - `< 4.0` sustained > 2.0 s → `FLAT_SIGNAL` (frozen/blank virtual camera or hardware privacy shutter showing solid color).

### 2.3 Reconnection & Backoff Policy
On `ret == False` or driver exception for 5 consecutive reads (~330–500 ms):
1. Release `VideoCapture` cleanly.
2. Emit `CameraStatusChanged(state=RECONNECTING)`.
3. Retry sequence: `1.0 s → 2.0 s → 4.0 s → 8.0 s → 15.0 s` (capped, checks `stop_event` in 100 ms slices for instant exit).
4. After 3 failed cycles, emit user-facing toast warning ("Camera unavailable — in use by another app or disconnected").

---

## 3. Face Tracking & Extra-Face Algorithm (`FaceTracker`)

### 3.1 Input
Normalized face detections from `FaceDetector`:
```python
@dataclass(frozen=True, slots=True)
class RawFaceDetection:
    cx: float          # normalized [0, 1]
    cy: float          # normalized [0, 1]
    w: float           # normalized [0, 1]
    h: float           # normalized [0, 1]
    score: float       # confidence [0, 1]
```

### 3.2 Primary User Selection Heuristic
When no track exists (startup / after confirmed absence / recalibration):
- Filter detections with `score >= face_min_confidence` (default `0.60`) and `h >= min_primary_height` (default `0.10`).
- Rank each face `i` by:
  $$S_{\text{init}}(i) = 0.55 \cdot \frac{\text{area}_i}{\max_j \text{area}_j} + 0.35 \cdot \left(1 - \frac{d_{\text{center}}(i)}{d_{\max}}\right) + 0.10 \cdot \text{score}_i$$
  where $d_{\text{center}}(i) = \sqrt{(c_x - 0.5)^2 + (c_y - 0.5)^2}$ and $d_{\max} = \sqrt{0.5}$.

When an existing primary track `(prev_cx, prev_cy, prev_w, prev_h)` exists:
- Compute IoU and normalized center distance to each candidate face.
- Prefer continuity:
  $$S_{\text{track}}(i) = 0.50 \cdot \text{IoU}(i, \text{prev}) + 0.20 \cdot \max(0, 1 - 2 d(i, \text{prev})) + 0.20 \cdot \text{area\_ratio}(i) + 0.10 \cdot \text{score}_i$$
- Match if `S_track >= 0.35` (or IoU ≥ 0.25). Update tracked box using EMA (`alpha = 0.45`).
- If unmatched, hold `last_seen_ts` and enter `GRACE` state until `loss_duration_s >= face_absence_timeout_s` (default `1.5 s`).

### 3.3 Extra-Face (Shoulder Surfer) Filtering
Every valid detection not matched to `primary_user` is evaluated as a candidate shoulder surfer:
1. Must pass `score >= extra_face_min_confidence` (default `0.55`).
2. Size gate: rejects tiny distant posters/TVs in background:
   - If primary face is present: `candidate_area >= extra_face_relative_area * primary_area` (default `0.20`, range `0.05–0.80`) **AND** `candidate_h >= 0.06`.
   - If primary face is absent: `candidate_h >= 0.08` (if someone else leans in while you stepped away!).
3. **Persistence debounce:** Candidate count ≥ 1 must persist for `extra_face_confirm_frames` (default `3` consecutive detector runs ≈ 300 ms at 10 Hz) before asserting `extra_face_confirmed = True`.
4. **Clear hold:** Returns to `0` after `clear_frames` (default `5` runs) with no extra face.

---

## 4. Head-Pose & Gaze Estimation (`GazeAnalyzer`)

### 4.1 Pose Extraction Strategy
Primary source: MediaPipe `FaceLandmarker` with `output_facial_transformation_matrixes=True`.
- Extract the 4×4 transformation matrix $M$ (OpenGL camera convention: +X right, +Y up, -Z forward).
- Extract the 3×3 rotation submatrix $R = M_{0:3, 0:3}$.
- Decompose into Euler angles (`yaw`, `pitch`, `roll` in degrees) using safe gimbal-guard decomposition (e.g., `cv2.RQDecomp3x3(R)` or explicit `atan2` formula verified by unit tests against known synthetic rotations).
- Flip sign conventions once at the boundary so the app uses intuitive **user-centric** directions (assuming mirrored webcam display or standard user POV—explicitly documented and tested):
  - `yaw > 0` → looking **RIGHT**
  - `yaw < 0` → looking **LEFT**
  - `pitch > 0` → looking **UP**
  - `pitch < 0` → looking **DOWN**

*Fallback:* If `facial_transformation_matrixes` is unavailable for any frame, run `cv2.solvePnP` (`SOLVEPNP_EPNP` / `ITERATIVE`) on 6 canonical landmarks: nose tip (`1`), chin (`152`), left eye outer corner (`33`), right eye outer corner (`263`), left mouth corner (`61`), right mouth corner (`291`).

### 4.2 Optional Secondary Iris Offset Signal (v1.0 Toggle)
When `use_iris_refinement == True` and landmarks `468–477` are present:
- Left eye horizontal ratio: `r_L = (iris_L.x - corner_outer_L.x) / (corner_inner_L.x - corner_outer_L.x)`
- Right eye horizontal ratio: `r_R = (iris_R.x - corner_inner_R.x) / (corner_outer_R.x - corner_inner_R.x)`
- Mean ratio `r = 0.5 * (r_L + r_R)`; deviations `|r - 0.5| > 0.16` add small directional nudge (±8° equivalent) only when head pose is near threshold.

### 4.3 Baseline Calibration & Smoothing
- **Calibration Offset:** User sits naturally facing the center of their primary monitor for 3 seconds (~18 landmarker samples). Compute trimmed median (`10%` trim) to get `(base_yaw, base_pitch, base_roll)`.
- **Relative Angles:** `yaw_rel = yaw - base_yaw`, `pitch_rel = pitch - base_pitch`.
- **EMA Filter:** `smooth_t = α * raw_t + (1 - α) * smooth_{t-1}` (`α = 0.35` default; adaptive lower `α = 0.20` when delta < 3° for jitter-free UI, higher `α = 0.55` when delta > 12° for snappy detection).

### 4.4 Direction Classification with Hysteresis
Defaults (configurable in Detection Settings):
- Enter threshold: `yaw_left = -28°`, `yaw_right = +28°`, `pitch_down = -22°`, `pitch_up = +22°`.
- Hysteresis margin: `h = 5°` (to return to `CENTER`, angle must drop inside `±23°` yaw and `-17° .. +17°` pitch).
- Dominant axis picked when both exceed threshold (`|yaw_rel| / T_yaw` vs `|pitch_rel| / T_pitch`).
- **Attention Timeout:** `away_duration_s` accumulates strictly while `direction != CENTER` (or while eye/head unavailable is excluded from gaze timer to avoid double-counting absence). Fires `gaze_away_confirmed = True` when `away_duration_s >= gaze_timeout_s` (default `3.0 s`).

---

## 5. Hand Gesture Recognition (`GestureAnalyzer`)

### 5.1 Open-Palm (Stop) Gesture Geometry
Using MediaPipe `HandLandmarker` (21 3D landmarks, `num_hands=1` by default for CPU savings; `2` only if needed):

A hand qualifies as **OPEN_PALM** when **all** rules pass simultaneously:
1. **Confidence:** `handedness_score >= min_hand_conf` (default `0.65`, mapped by sensitivity preset).
2. **Scale Gate:** Wrist-to-middle-MCP length (`palm_size = dist(0, 9)`) ≥ `min_palm_ratio` (default `0.09` of frame height) — ignores tiny background hands.
3. **Finger Extension (4 fingers: index, middle, ring, pinky):**
   - For each finger `(mcp, pip, dip, tip)`:
     - Tip is farther from wrist than PIP: `dist(0, tip) > 1.15 * dist(0, pip)`.
     - Straightness angle at PIP joint `∠(mcp, pip, tip) >= 145°` (adjustable by sensitivity).
4. **Thumb Extension:**
   - Distance from thumb tip (`4`) to index MCP (`5`) ≥ `0.60 * palm_size`.
   - Distance from thumb tip (`4`) to pinky MCP (`17`) ≥ `1.15 * dist(thumb_ip(3), pinky_mcp(17))` OR angle `∠(1, 2, 4) >= 140°`.
5. **Upright / Stop Orientation:**
   - Wrist (`0`) is below middle MCP (`9`) in image space (`lm[9].y < lm[0].y - 0.04`).
6. **Finger Spread Check (prevents flat wave / casual resting hand):**
   - Mean angular/lateral gap between adjacent fingertips ≥ `0.22 * palm_size`.

### 5.2 Temporal Dwell & Cooldown
- Gesture must match continuously for `dwell_time_s` (default `0.45 s`; allow 1-frame dropout tolerance so a fleeting landmark glitch doesn't reset progress unfairly).
- Emit `dwell_progress ∈ [0.0, 1.0]` for subtle Live Monitor ring feedback.
- On crossing `1.0`, emit `triggered = True`, enter `cooldown_s` (default `2.0 s`), and require hand to leave `OPEN_PALM` before re-arming (edge-triggered, not level-triggered!).

### 5.3 Sensitivity Presets

| Preset | `min_hand_conf` | Finger Angle | `min_palm_ratio` | `dwell_time_s` | `cooldown_s` |
| --- | --- | --- | --- | --- | --- |
| **Low (Strict)** | 0.78 | ≥ 155° | 0.12 | 0.70 s | 2.5 s |
| **Medium (Default)** | 0.65 | ≥ 145° | 0.09 | 0.45 s | 2.0 s |
| **High (Sensitive)** | 0.55 | ≥ 135° | 0.07 | 0.30 s | 1.5 s |

---

## 6. Privacy Engine: Risk Scoring & FSM Logic

### 6.1 Weighted Threat Scoring Formula
Evaluated on every `Engine` tick (on new `VisionObservation` or periodic 100 ms heartbeat so timers progress even if camera pauses/slows):

$$R_{\text{raw}} = \min\Big(100,\; w_{\text{extra}} \cdot E + w_{\text{away}} \cdot A + w_{\text{gaze}} \cdot G + w_{\text{gesture}} \cdot P\Big) \cdot m_{\text{app}}$$

Where each signal ∈ `[0, 1]`:
- `E`: Extra face signal (`0.0` none, `0.45` during debounce frames, `1.0` confirmed extra face).
- `A`: User absence signal (`0.0` present, linear ramp `0.0 → 0.5` across grace window, `1.0` confirmed absent).
- `G`: Gaze away signal (`0.0` center, linear ramp `0.0 → 0.6` from 0 to `gaze_timeout_s`, `1.0` confirmed away).
- `P`: Instant palm gesture trigger (`1.0` on trigger event).
- `m_app`: Protected app policy multiplier (`1.0` normal, `1.25` when configured high-sensitivity app is in foreground, `0.0` when excluded app is active).

Default Weights (Configurable via Sensitivity Profiles):

| Profile | `w_extra` | `w_away` | `w_gaze` | `warn_thr` | `protect_thr` | `lock_after_s` |
| --- | --- | --- | --- | --- | --- | --- |
| **Relaxed** | 70 | 60 | 40 | 45 | 70 | Off |
| **Balanced (Default)** | 85 | 75 | 55 | 40 | 65 | 30 s (optional) |
| **Strict** | 100 (instant) | 90 | 75 | 30 | 50 | 10 s |

### 6.2 Score Smoothing & Asymmetric Decay
- **Attack (score rising):** Fast response (`τ_attack = 0.25 s`) so real threats trigger promptly.
- **Release (score falling):** Controlled decay (`τ_release = 1.2 s`) so brief occlusions or head bobbing don't flicker overlays on/off.
- **Instant Overrides:** `HOTKEY_PROTECT`, `HOTKEY_LOCK`, `PALM_GESTURE` (when mapped to protect/lock), and `extra_face_instant=True` bypass the EMA attack filter and immediately force state transition.

### 6.3 Precedence of Simultaneous Triggers
1. `QUIT` / Fatal Shutdown
2. `MANUAL_LOCK_HOTKEY` (highest security override → `LOCKING`)
3. `MANUAL_PROTECT_HOTKEY` / `PALM_GESTURE` (→ `PROTECTED` or `LOCKING` per mapping, sets `manual_latch` for hotkey)
4. `EXCLUDED_APP` (suspends *automatic* visual threats only; manual hotkeys still work!)
5. `EXTRA_FACE_CONFIRMED` (highest automatic threat)
6. `ABSENCE_CONFIRMED`
7. `GAZE_AWAY_CONFIRMED`

---

## 7. Windows Integration & Protection Execution

### 7.1 Multi-Monitor Privacy Overlay & Dimming
- Listen to `QGuiApplication.screenAdded`, `screenRemoved`, and per-screen `geometryChanged` / `logicalDotsPerInchChanged`.
- Maintain one frameless top-level `QWidget` per active `QScreen`:
  - Window flags: `FramelessWindowHint | WindowStaysOnTopHint | Tool | NoDropShadowWindowHint`.
  - Geometry: set explicitly to `screen.geometry()` AND ensure `windowHandle().setScreen(screen)` before `show()` (prevents Windows mixed-DPI coordinate scaling bugs!).
  - Background: Solid opaque dark navy gradient / frosted graphic vector pattern (`#0A0F1E` @ 98–100% alpha for **Overlay**, configurable `#050814` @ `20%–95%` alpha for **Dim**).
  - Click-through for soft warning dim: toggle `WindowTransparentForInput` (`WS_EX_TRANSPARENT | WS_EX_LAYERED` via Qt attribute `WA_TransparentForMouseEvents`).
  - Hard overlay: blocks clicks and keyboard focus (optional `Escape` does *not* bypass when `manual_latch` or `extra_face` unless configured).
  - Re-assert topmost (`SetWindowPos(HWND_TOPMOST, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)`) on a gentle 1 s timer only while `PROTECTED` so notifications/taskbar don't steal Z-order.

### 7.2 Workstation Locking & Session Monitoring
- Invoke `ctypes.windll.user32.LockWorkStation()`. Check return value (`bool`); if `0`, log Win32 `GetLastError()` and fall back to keeping fullscreen `PROTECTED` overlay active!
- Register a hidden Qt/Win32 message window (`win32gui` or Qt `QAbstractNativeEventFilter` receiving `WM_HOTKEY`, `WM_WTSSESSION_CHANGE`, `WM_POWERBROADCAST`).
- Call `wtsapi32.WTSRegisterSessionNotification(hwnd, NOTIFY_FOR_THIS_SESSION)`:
  - `WTS_SESSION_LOCK (0x7)` → transition to `LOCKED`, pause camera worker (LED turns off).
  - `WTS_SESSION_UNLOCK (0x8)` → resume monitoring if `auto_resume_after_unlock == True`.
- Handle `WM_POWERBROADCAST`:
  - `PBT_APMSUSPEND` → cleanly release camera handle before OS sleeps.
  - `PBT_APMRESUMEAUTOMATIC` → wait 1.5 s settle delay, then re-open camera.

### 7.3 Global Hotkeys
- Use Win32 `RegisterHotKey(hwnd, hotkey_id, fsModifiers | MOD_NOREPEAT, vk)` on the Qt main thread's native window handle.
- `MOD_NOREPEAT` prevents hotkey spam when a key is held down.
- Default bindings (all user-remappable):
  - **Panic Privacy Overlay Toggle:** `Ctrl + Alt + Shift + P`
  - **Instant Windows Lock:** `Ctrl + Alt + Shift + L`
  - **Pause / Resume Shield:** `Ctrl + Alt + Shift + S`
  - **Dismiss Soft Overlay:** `Ctrl + Alt + Shift + D`

### 7.4 Protected App Awareness
- Polled on `AirSign-Engine` tick at ≤ 2 Hz (500 ms interval — negligible CPU).
- `hwnd = user32.GetForegroundWindow()` → `GetWindowThreadProcessId(hwnd, &pid)` → `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)` → `QueryFullProcessImageNameW`.
- Extract executable basename lowercased (e.g., `keepassxc.exe`, `code.exe`, `zoom.exe`, `teams.exe`).
- **Privacy Note:** Window *titles* are **not** stored in SQLite logs unless user explicitly enables title matching and never saved verbatim to disk. Use `PROCESS_QUERY_LIMITED_INFORMATION` (least privilege — works without Administrator elevation!).

### 7.5 Windows 11 Glassmorphism Rendering Note
- Use `DwmSetWindowAttribute` (`DWMWA_USE_IMMERSIVE_DARK_MODE = 20`, `DWMWA_WINDOW_CORNER_PREFERENCE = 33` rounded corners `DWMWCP_ROUND = 2`).
- Optional `DWMWA_SYSTEMBACKDROP_TYPE = 38` (`DWMSBT_TRANSIENTWINDOW = 3` Acrylic or `DWMSBT_MAINWINDOW = 2` Mica) on Windows 11 build ≥ 22621 only! Check `sys.getwindowsversion().build >= 22621`; fall back gracefully to styled opaque deep-navy surface (`#0A0F1E`) on Windows 10 or when transparency effects are disabled in Windows Settings.

### 7.6 Single-Instance Guard & Startup
- Named mutex: `Local\AirSign_SingleInstance_Mutex_v1` via `CreateMutexW`.
- If `GetLastError() == ERROR_ALREADY_EXISTS`: find existing window via `FindWindowW` / named pipe or registered window message `RegisterWindowMessageW("AIRSIGN_SHOW_WINDOW")`, signal it to restore, and exit with code `0`.
- Launch at Windows Sign-in: write/remove `"AirSign"` value under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` pointing to `"<exe_path>" --minimized` (no Admin required).

---

## 8. Error Handling & Resilience

| Failure Mode | Detection | Recovery Action |
| --- | --- | --- |
| Webcam unplugged mid-session | `cap.read()` returns `False` × 5 | Release handle, `RECONNECTING` exponential backoff, tray warning |
| Webcam locked by Zoom/Teams | `VideoCapture.isOpened() == False` | Backoff retry + show "Camera in use" badge |
| Corrupt `.task` model file | SHA-256 mismatch or MediaPipe init exception | Disable only affected detector (e.g., Hand), keep Face working if intact, alert user |
| Hotkey already taken by another app | `RegisterHotKey` returns `0` | Continue running without that hotkey, highlight row amber in Gesture & Hotkey Settings |
| `LockWorkStation` fails | Returns `0` | Keep fullscreen Privacy Overlay active, log `LOCK_FAILED` error event |
| Corrupt `config.json` | `JSONDecodeError` or schema validation fail | Try `config.json.bak` → else regenerate defaults, save broken file as `config.corrupt.<ts>.json` |
| SQLite DB locked/corrupt | `sqlite3.DatabaseError` | Rotate corrupt DB to `.corrupt.<ts>.db`, recreate fresh schema, keep protection running in-memory |
| Unhandled worker exception | Top-level `try/except` in every worker `run()` | Log traceback (redacted paths), emit `ERROR` state, never silently kill monitoring thread |
