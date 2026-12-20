# AirSign 2.0 — User Guide

## 1. First-Run Wizard
On first launch, AirSign guides you through 10 quick steps: Welcome, Privacy Explanation, Camera Selection, Camera Verification, Primary User Calibration, Detection Sensitivity, Protection Preferences, Hotkey Setup, Initial Shield Test, and Finish.

## 2. Navigation Overview (13 Views)
- **Overview:** Toggle protection ON/OFF, monitor the Risk Index (`0–100`), switch modes, open Quick Shield, and review recent activity.
- **Live Monitor:** Preview your camera locally in RAM, hide the preview while monitoring continues, switch cameras, and recalibrate.
- **Privacy Radar:** Animated camera-relative radar (`~70° FOV`) displaying your calibrated anchor, potential observer blips, Entry/Exit log, and risk contributors. *(Note: orientation is approximate and does not prove screen reading.)*
- **Detection Engine:** Adjust face sensitivity, head yaw/pitch thresholds, blink filtering grace, persistence frames, target FPS, and resolution.
- **Protection Center:** Configure overlay style/opacity/message, multi-monitor coverage, dimming, recovery countdown, and explicit opt-in automatic Windows locking.
- **App Guard:** Add/remove per-application sensitivity or exclusion rules (e.g., `zoom.exe` excluded, `keepassxc.exe` strict).
- **Gesture Studio:** Monitor live gestures and configure enable/disable, action, confidence, dwell, and cooldown for all 5 gestures.
- **Automation:** Choose Work, Strict, Meeting, Presentation, Maximum Privacy, or Custom profiles; configure schedules and idle protection.
- **Activity Center:** Filter/search SQLite metadata timeline, export CSV, or clear history.
- **Performance:** View live rolling CPU %, RAM MB, inference latency, and FPS charts.
- **Privacy Center:** Check storage breakdown, retention period, clear history, and run the live Privacy Self-Audit.
- **Settings:** Configure HKCU sign-in startup, minimize-to-tray, notifications, Quick Shield, and data directory.
- **About:** View Shutter Frame brand details, model SHA-256 checksums, and platform limitations.

## 3. Default Global Hotkeys
- **`Ctrl+Alt+Shift+P`:** Instant Privacy Shield (manual latch)
- **`Ctrl+Alt+Shift+D`:** Recover / Dismiss Screen
- **`Ctrl+Alt+Shift+L`:** Lock Windows Workstation
- **`Ctrl+Alt+Shift+S`:** Pause / Resume Monitoring

## 4. System Tray Actions
Right-click the Shutter Frame icon in the Windows notification area for **Open AirSign**, **Toggle Protection**, **Pause Monitoring**, **Quick Shield**, **Lock Now**, and **Exit**. Closing the main window minimizes to the tray by default.
