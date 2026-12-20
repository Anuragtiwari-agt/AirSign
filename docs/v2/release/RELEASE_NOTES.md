# AirSign 2.0.0 — Release Notes

**Release Date:** 2026-12-20  
**Installer:** `AirSign-Setup-2.0.0.exe` (x64, per-user, no Admin required)  
**Brand Identity:** Shutter Frame (`airsign.ico`, multi-res 16–256 px)

## Highlights
AirSign 2.0 upgrades the privacy shield into a full offline cybersecurity desktop suite:
- **13-View Windows 11 Dark Glassmorphism Interface** with animated camera-relative **Privacy Radar**, real-time **Performance** charts, **Privacy Center** self-audit, and floating **Quick Shield** widget.
- **5-Gesture Recognition** (`OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, `HAND_WAVE`) with dwell validation and cooldowns.
- **Tiered Risk Intelligence (`0–100`, Levels `0–4`)** with correlated-signal de-duplication, recovery countdown, and explicit opt-in emergency OS lock protection.
- **App Guard & Smart Automation** featuring 5 built-in presets, custom profiles, weekday/overnight schedules, and idle protection.
- **10-Step First-Run Setup Wizard** for smooth zero-friction onboarding.

## Verification Summary
- **`ruff check`:** All checks passed
- **`pytest --cov=airsign`:** `91 passed` (`82%` coverage) + new First-Run Wizard test
- **Security:** `0` saved frames, `0` outbound sockets, `0` forbidden Win32 APIs, `3/3` SHA-256 verified models
- **Performance (`640×480 @ 15 FPS`):** `23.98 ms` p50, `9.97%` CPU (worst-case all-models stress), `268.1 MB` RAM, `746.4 ms` UI startup

## Known Limitations
- Unsigned binary (Windows SmartScreen may show "Unknown Publisher" on other PCs until Authenticode signing is applied).
- Cannot draw over UAC consent prompts, Lock Screen, `Ctrl+Alt+Del`, or exclusive-fullscreen DirectX/Vulkan surfaces.
- Formal multi-subject real-world lighting/glasses accuracy benchmarking and 24-hour RAM soak testing remain recommended before wide public GA rollout.
