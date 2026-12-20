# AirSign `v1.0.0` Release Notes

**Release Date:** December 20, 2026  
**Edition:** Windows x64 Standalone & Inno Setup Installer  
**Brand Mark:** **Shutter Frame** (`assets/brand/airsign.ico`)

---

## Highlights
1. **100% Offline, CPU-Only Anti-Shoulder-Surfing Shield:** Real-time detection of extra viewers, primary-user absence, head-pose/gaze aversion, and open-palm stop gestures — zero internet connections, zero telemetry, zero saved webcam frames.
2. **All Phase 5 QA Fixes Shipped:** Includes automatic webcam pause/resume on Windows lock (`Win + L`), taskbar minimize preview gating, tampered-config bounds clamping, `OVEREXPOSED` lighting fix, and single-instance mutex protection.
3. **Polished Windows 11 Dark Glassmorphism UI:** 8 fully wired pages (`Overview`, `Live Monitor`, `Detection`, `Protection`, `Gestures & Hotkeys`, `Activity`, `Settings`, `About`), dynamic **Shutter Frame** state icon, System Tray controls, and minimal-metadata SQLite timeline.
4. **Professional Per-User Installer:** `AirSign-Setup-1.0.0.exe` installs cleanly with no Administrator rights, displays a clear Privacy & Permissions summary, offers opt-in Desktop shortcut and Windows Startup entries, and asks whether to preserve settings on uninstall.

---

## Verification Summary (Windows 11 x64, 12 Logical CPUs, 15.7 GB RAM)
- **Automated Tests:** `51 / 51` passed (`78%` statement coverage)
- **Lint:** `ruff check` clean (`0` errors)
- **Performance (CPU-only):** Eco `0.71%` avg CPU (`2.81 ms` median), Balanced `2.10%` avg CPU (`6.68 ms` median), `--self-test` `~3.6 s`
- **Security Audit:** `0` outbound network sockets, `0` saved image/video files, `0` keylogger hooks, `0` screen scraping APIs, SHA-256 verified offline MediaPipe models

---

## Known Limitations (Disclosed Honestly)
- **Unsigned Binary:** `AirSign.exe` and `AirSign-Setup-1.0.0.exe` are not Authenticode code-signed yet; Windows SmartScreen may show an "Unknown Publisher" prompt on other PCs.
- **Full GUI Memory Footprint:** ~`384 MB` RSS due to Qt6 + MediaPipe's required `matplotlib` import (well within typical 8–16 GB Windows laptops).
- **Windows OS Boundaries:** User-mode overlays cannot cover Secure Desktop (UAC prompts / Lock Screen) or exclusive-fullscreen DirectX/Vulkan games.
- **Consumer Webcam Limits:** Coarse head-pose gaze estimate rather than exact pixel eye-tracking; limited 2D RGB photo-spoofing resistance.
- **Dual-Monitor Mixed DPI & 2-Hour Soak:** Automated multi-screen widget sync passes, though extended live dual-monitor mixed-DPI testing on varied hardware is recommended for enterprise rollout.
