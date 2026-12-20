# AirSign 2.0 — Troubleshooting Guide

## Webcam Not Opening / Showing "Camera Disconnected"
- Confirm no other app (Zoom, Teams, Camera app, OBS) holds exclusive webcam control.
- Check **Windows Settings → Privacy & security → Camera → Let desktop apps access your camera**.
- Open **Live Monitor**, click **Rescan**, and pick the correct camera index.
- Use **Meeting Mode** or add conferencing apps to **App Guard** (`exclude`).

## Screen Overlay Doesn't Cover UAC / Lock Screen / Fullscreen Game
- Windows isolates **UAC prompts, Lock Screen, and `Ctrl+Alt+Del`** on the Secure Desktop; no user-mode app can draw over them.
- Exclusive-fullscreen DirectX/Vulkan games and hardware DRM video may render above topmost overlays; switch games to **Borderless Windowed** if coverage is needed.

## High CPU Usage or Low FPS
- In **Detection Engine**, select **`640×480 @ 15 FPS`** (Balanced) or **`480×360 @ 10 FPS`** (Eco).
- Avoid `1280×720` on CPU-only laptops (benchmark worst-case throughput drops to `2.0 FPS`).

## Too Many False Alerts
- Run **Primary User Calibration** with only your face visible.
- Switch to **Meeting Mode** or **Presentation Mode** when others are expected nearby.
- Increase **Additional-Face Persistence** or **Yaw/Pitch Away Threshold** in **Detection Engine**.

## Global Hotkey Not Responding
- Another app may already own the same shortcut. Change the hotkey in the First-Run Wizard or close the conflicting app.
- The **Recover Screen** button on the primary overlay and **System Tray → Exit** remain accessible even if a hotkey conflicts.

## Logs & Self-Test Diagnostics
- Crash log: `%LOCALAPPDATA%\AirSign\logs\crash_v2.log`
- Self-test output: `%LOCALAPPDATA%\AirSign\logs\self_test_v2.json`
- Run `"$env:LOCALAPPDATA\Programs\AirSign\AirSign.exe" --self-test` to confirm model integrity and dependencies.
