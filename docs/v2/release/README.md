# AirSign 2.0 — AI-Powered Webcam Privacy & Anti-Shoulder-Surfing Shield

AirSign 2.0 is a **100% offline, CPU-only Windows desktop privacy protection application**. It uses local MediaPipe computer vision models to detect potential shoulder-surfing, track user attention, recognize hand gestures, and activate configurable screen protection without sending a single frame or byte of telemetry to the cloud.

## Key Features
- **Local CPU Vision Engine:** Multi-face detection, calibration-anchored primary user tracking, persistent ephemeral visitor IDs with Entry/Exit events, coarse head-pose/iris gaze, blink counting & eye closure, lighting/obstruction/camera-freeze detection, and **5 hand gestures** (`OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, `HAND_WAVE`).
- **Configurable Risk Engine (`0–100`):** Correlated-signal de-duplication, confidence weighting, leaky-integrator accumulation, recovery hysteresis, and **Levels 0–4** (`MONITORING`, `WARNING`, `DIMMING`, `PRIVACY SHIELD`, `EMERGENCY`).
- **Enhanced Multi-Monitor Protection:** Borderless topmost overlay with fade-in animation, recovery countdown, click-through dimming, `LockWorkStation()` integration (explicit opt-in only for auto-lock), and floating **Quick Shield** widget.
- **App Guard & Automation:** Per-application sensitivity/exclusion rules, 5 built-in presets (**Work**, **Strict**, **Meeting**, **Presentation**, **Maximum Privacy**), custom profiles, weekday/overnight schedules, and idle protection.
- **13-View Windows 11 Dark Glassmorphism UI:** Overview, Live Monitor, Privacy Radar, Detection Engine, Protection Center, App Guard, Gesture Studio, Automation, Activity Center, Performance, Privacy Center (with live self-audit), Settings, and About.
- **10-Step First-Run Setup Wizard:** Guided onboarding for privacy, camera selection, calibration, sensitivity, protection preferences, hotkeys, and initial shield test.

## Quick Launch
- **Installer:** Run `dist\installer\AirSign-Setup-2.0.0.exe` (per-user install, no Administrator rights required).
- **From source:** `.\.venv\Scripts\python.exe launch_airsign_v2.py`

## Privacy Guarantee
Zero frame storage · Zero cloud uploads · Zero outbound network requests · Zero keystroke hooks · Local SHA-256 verified MediaPipe models.

## Documentation
- [USER_GUIDE.md](USER_GUIDE.md)
- [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)
- [PRIVACY_POLICY.md](PRIVACY_POLICY.md)
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- [CHANGELOG.md](CHANGELOG.md)
- [RELEASE_NOTES.md](RELEASE_NOTES.md)
