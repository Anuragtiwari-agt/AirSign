# AirSign 2.0 — Installation Guide

## System Requirements
- **OS:** Windows 10 (64-bit, 2004+) or Windows 11 (64-bit)
- **CPU:** Dual-core x64 processor or newer (GPU is **not** required)
- **RAM:** 4 GB minimum (8 GB recommended)
- **Webcam:** Standard UVC webcam (recommended `640×480` @ `15 FPS` or better)
- **Disk Space:** ~350 MB free
- **Privileges:** Standard user account (**no Administrator elevation required**)

## Installing with Inno Setup (`AirSign-Setup-2.0.0.exe`)
1. Run `AirSign-Setup-2.0.0.exe`.
2. Review the Privacy & Permissions Summary.
3. Choose the installation directory (default: `%LOCALAPPDATA%\Programs\AirSign`).
4. Optional tasks:
   - Create a Desktop shortcut
   - Launch AirSign minimized at Windows sign-in (**unchecked by default**)
5. Click **Install**, then **Finish** to launch the First-Run Setup Wizard.

## Silent Install (IT / Automated)
```powershell
.\AirSign-Setup-2.0.0.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
```

## Headless Self-Test
Verify all bundled dependencies, MediaPipe models, and SHA-256 checksums without opening a webcam:
```powershell
"$env:LOCALAPPDATA\Programs\AirSign\AirSign.exe" --self-test
```
Exit code `0` confirms `self_test: "OK"` and `3/3` models `VERIFIED`.

## Uninstalling
Uninstall via **Windows Settings → Apps → AirSign** or the Start Menu shortcut. You will be prompted to either **keep** or **delete** local settings and activity history under `%LOCALAPPDATA%\AirSign\`.
