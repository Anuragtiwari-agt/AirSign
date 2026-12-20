# AirSign User Guide (`v1.0.0`)

## 1. First Launch & Calibration
1. Open **AirSign** from your Start Menu or Desktop.
2. On first launch, AirSign automatically creates `%LOCALAPPDATA%\AirSign\` with safe defaults (`allow_auto_os_lock = false`) and arms protection.
   - *Even before calibrating*, stepping away (**0 faces**) or having a second person appear (**2+ faces**) activates the privacy shield.
3. For best accuracy, open **Live Monitor**, ensure **only your face** is visible in good lighting, and click **Calibrate Primary User**.
4. Look naturally at the center of your screen for ~3 seconds until the progress bar completes. AirSign saves your spatial anchor, neutral head-pose baseline, eye baseline, lighting check, and alignment hint automatically.

---

## 2. Understanding the Interface
- **Overview:** Large Shield ON/OFF toggle, current protection state pill, Threat Score radial gauge (`0–100`), 6 live KPI cards (faces, primary tracking, gaze, camera, CPU%, monitoring duration), quick **Protect Screen Now** / **Lock Windows** buttons, and recent SQLite events.
- **Live Monitor:** Real-time local webcam preview with toggleable Face Boxes, Gaze/Eyes axes, Hand Landmarks, HUD overlay, **Show Preview** switch (turn off to save CPU while keeping monitoring active), camera selector, and calibration progress.
- **Detection Settings:** Tune face confidence, additional-face delay, gaze yaw sensitivity, looking-away timeout, target FPS, resolution, CPU power profile (`Eco`, `Balanced`, `Performance`), and recalibration.
- **Protection Settings:** Toggle fullscreen privacy overlay & style (`Frosted Navy`, `Minimal Dark`, `Opaque Black`), screen dimming & opacity, discretion toggle (hide/show threat reason), explicit opt-in for automatic Windows locking, recovery hold delay, and protected/excluded app lists (`zoom.exe`, `teams.exe`, `keepassxc.exe`, etc.).
- **Gestures & Hotkeys:** Enable/disable open-palm instant trigger, choose sensitivity (`Low`, `Medium`, `High`), tune dwell duration, watch the live dwell preview bar, and customize all 4 global hotkeys (shows green `ACTIVE` or red `CONFLICT`).
- **Activity:** Search and filter minimal-metadata local event history, export CSV, or clear history.
- **Settings:** Configure auto-arm on launch, minimize-to-tray on close, notifications, optional **Launch at Windows sign-in**, retention period, open data folder, or reset defaults.
- **About:** Verify live SHA-256 integrity of all 3 bundled MediaPipe models and review honest privacy guarantees & technical limits.

---

## 3. Regaining Control & Recovery
AirSign is designed so you can **never get locked out of your screen**:
- **Auto-recovery:** When an automatic threat clears and the recovery hold timer elapses, the shield dismisses cleanly.
- **Recover button:** Click **Recover Screen** on the primary monitor overlay.
- **Recovery hotkey:** Press **`Ctrl + Alt + Shift + D`** anytime (even for manually latched shields).
- **Escape key:** Dismisses automatic (unlatched) overlays when enabled.
- **Manual Windows Lock:** Click **Lock Windows** or press **`Ctrl + Alt + Shift + L`**.

---

## 4. Troubleshooting
| Issue | Solution |
| --- | --- |
| Camera shows `RECONNECTING` / unavailable | Close Zoom/Teams/browser tabs using the webcam, check Windows Camera privacy settings (`Settings → Privacy & security → Camera`), or check your laptop's physical camera shutter. |
| Screen didn't protect when looking away | Open **Live Monitor** and run **Calibrate Primary User** so your neutral yaw/pitch baseline is set accurately. |
| Hotkey badge shows `CONFLICT` | Another app already registered that combination; click the field in **Gestures & Hotkeys** and assign a different combo. |
| Want lower CPU/battery usage | Switch CPU Power Profile to **Eco** (`480×360 @ 10 fps`) in **Detection Settings** and toggle **Show Preview** OFF when not viewing Live Monitor. |
| Windows SmartScreen prompt | Because this release build is not Authenticode-signed yet, click **More info → Run anyway** only if you built or obtained it from a trusted source. |

---

## 5. Uninstalling
Open **Windows Settings → Apps → Installed apps → AirSign → Uninstall**. During interactive uninstall you can choose **Yes** to preserve your settings/history in `%LOCALAPPDATA%\AirSign\` or **No** to delete all local AirSign data.
