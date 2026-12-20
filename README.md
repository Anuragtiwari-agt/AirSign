<a id="top"></a>
<!-- ═══════════════════════════════════════════════════════════════════════════
     HEADER
     ═══════════════════════════════════════════════════════════════════════════ -->
<div align="center">

<img src="assets/brand/airsign-readme-header.svg" alt="AirSign 2.0 — AI Webcam Privacy & Anti-Shoulder-Surfing Shield Header" width="100%" />

<br/><br/>

<img src="assets/media/airsign-hero-banner.gif" alt="AirSign 2.0 — Animated Shutter Frame Showcase" width="820" />

<br/><br/>

[![Latest Release](https://img.shields.io/badge/Latest%20Release-v2.0.0%20(Recommended)-36D99A?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v2.0.0)
[![Legacy Release](https://img.shields.io/badge/Legacy-v1.0.0-657994?style=for-the-badge)](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v1.0.0)
[![Inference](https://img.shields.io/badge/Inference-100%25%20Offline%20CPU-55C8FF?style=for-the-badge)](https://github.com/Anuragtiwari-agt/AirSign#-privacy--security-by-design)
[![Tests](https://img.shields.io/badge/Tests-91%20Passed%20(82%25%20Cov)-36D99A?style=for-the-badge)](https://github.com/Anuragtiwari-agt/AirSign#-verification--benchmarks)

**[🎬 Live Desktop App Demo](#-desktop-application-demo) · [📦 Downloads (v2.0.0 Recommended)](#-releases--downloads) · [✨ Features](#-key-features) · [🚀 Quick Start](#-quick-start) · [🛠️ Build](#-building-from-source) · [📚 Docs](#-documentation)**

</div>

---

**AirSign** is a **100% offline, CPU-only Windows desktop privacy shield** that uses local webcam computer vision (MediaPipe Tasks + OpenCV) and a Windows 11–inspired dark glassmorphism interface (PySide6) to detect potential shoulder-surfing, track user attention, recognize touchless hand gestures, and trigger configurable screen protection—without saving a single frame or making any outbound network requests.

---

## 🎬 Desktop Application Demo

Watch the **live AirSign 2.0 Windows Desktop Application** in action across Overview, animated Privacy Radar, 5-Gesture Studio, Protection Center, App Guard, Performance charts, and Privacy Self-Audit:

<div align="center">

[![AirSign 2.0 Live Desktop Application Demo](assets/media/airsign-explainer-preview.gif)](https://github.com/Anuragtiwari-agt/AirSign/raw/main/assets/media/airsign-explainer.mp4)

**[▶ Download / Play Full HD Desktop App Demo (`airsign-explainer.mp4`, 1.75 MB)](https://github.com/Anuragtiwari-agt/AirSign/raw/main/assets/media/airsign-explainer.mp4)** · **[View in `v2.0.0` Release](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v2.0.0)**

</div>

<details>
<summary><b>📋 What's shown in the Desktop Demo (7 live scenes)</b></summary>

1. **Overview Dashboard** — Live Risk Gauge (`0–100`), main protection toggle, mode pills, and 9 real-time KPI cards.
2. **Privacy Radar** — Animated camera-relative FOV (`~70°`) tracking the calibrated primary user and incoming visitor (`ID#2`).
3. **Gesture Studio** — Real-time activation dwell meter and 5 touchless gestures (`OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, `HAND_WAVE`).
4. **Protection Center** — Levels `0–4` escalation, multi-monitor overlay, dimming, recovery countdown, and opt-in OS lock controls.
5. **App Guard** — Per-application sensitivity rules (`KeePassXC` strict, `Zoom` excluded).
6. **Performance** — Real rolling `CPU %`, `RAM MB`, `Inference ms`, and `FPS` telemetry charts.
7. **Privacy Center** — Live self-audit confirming `3/3` SHA-256 models, `0` saved frames, and `0` outbound sockets.

</details>

---

## 📦 Releases & Downloads

> **Latest at Top:** Always install **`v2.0.0` (Recommended)** for the complete 13-view UI, 5 hand gestures, Privacy Radar, App Guard, Smart Automation, and First-Run Setup Wizard.

| Version | Status | Installer | Size | Key Highlights |
| :--- | :--- | :--- | :--- | :--- |
| **[v2.0.0](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v2.0.0)** | **⭐ Latest · Recommended** | [`AirSign-Setup-2.0.0.exe`](https://github.com/Anuragtiwari-agt/AirSign/releases/download/v2.0.0/AirSign-Setup-2.0.0.exe) | `123.79 MB` | 13-view Fluent UI, Privacy Radar, **5 hand gestures**, `0–100` Risk Engine (Levels `0–4`), Quick Shield, App Guard, 5 Automation modes + schedules, blink/closure & camera freeze monitor, 10-step First-Run Wizard |
| **[v1.0.0](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v1.0.0)** | Legacy MVP | [`AirSign-Setup-1.0.0.exe`](https://github.com/Anuragtiwari-agt/AirSign/releases/download/v1.0.0/AirSign-Setup-1.0.0.exe) | `123.69 MB` | Initial offline CPU MVP: extra-face & absence shield, coarse gaze, open-palm gesture, 8-view UI, overlay/dim/lock, system tray |

### ⭐ v2.0.0 (Recommended — Latest)
- **Installer SHA-256:** `5ADB7CBB9127C46C6FBD902F58745B6E0887AABF077B3BC604C2FCB72F12048F`
- **Release Notes:** [docs/v2/release/RELEASE_NOTES.md](docs/v2/release/RELEASE_NOTES.md) · [docs/v2/release/CHANGELOG.md](docs/v2/release/CHANGELOG.md)
- **Includes:** Standalone PyInstaller bundle (`2.0.0.0`), Inno Setup per-user installer (Desktop & Start Menu shortcuts, optional HKCU startup, config-preservation prompt on uninstall), and 10-step First-Run Setup Wizard.

### v1.0.0 (Initial MVP)
- **Release Notes:** [RELEASE_NOTES.md](RELEASE_NOTES.md) · [CHANGELOG.md](CHANGELOG.md)
- **Includes:** Core offline MediaPipe CPU pipeline, Shutter Frame brand identity, Phase 3 protection FSM, and 8-view PySide6 desktop interface.

---

## ✨ Key Features

### 1. Local CPU Computer Vision Engine
- **Multi-Face & Persistent Tracking:** Calibration-anchored primary user tracking (never assumes the largest face is you) with persistent ephemeral secondary visitor IDs, `ENTER`/`EXIT` events, and coarse observer orientation estimation.
- **Attention, Blink & Eye Closure:** Coarse head-pose + iris offset classification (`LOOKING_AT_SCREEN`, `LEFT`, `RIGHT`, `UP`, `DOWN`, `FACE_NOT_VISIBLE`, `UNCERTAIN`), EAR hysteresis blink counter/BPM, and sustained closure detection.
- **5 Touchless Hand Gestures:** `OPEN_PALM`, `TWO_FINGERS`, `THUMBS_UP`, `CLOSED_FIST`, and `HAND_WAVE` with dwell validation, dropout grace, and per-gesture cooldowns.
- **Environment Health Monitor:** Temporal obstruction warning, MAD-based camera-freeze detection, and lighting quality scoring.

### 2. Intelligent Risk Engine & Protection (Levels 0–4)
- **Correlated-Signal De-duplication:** Prevents double-counting observer orientation without an extra face or `looking_away` when the primary face is missing; routes disconnected/frozen cameras to `is_degraded_camera` instead of false alerts.
- **5 Escalation Tiers (`0–100` heuristic score):** `LEVEL 0 Monitoring` (`0–24`) → `LEVEL 1 Warning` (`25–49`) → `LEVEL 2 Dimming` (`50–74`) → `LEVEL 3 Privacy Shield` (`75–100`) → `LEVEL 4 Emergency` (Windows `LockWorkStation()`, **explicit opt-in only**).
- **Enhanced Multi-Monitor Overlay & Quick Shield:** Animated fade-in, live recovery countdown bar, dynamic display-change sync, `emergency_dismiss()`, and draggable floating Quick Shield pill.

### 3. App Guard, Smart Automation & 13-View Fluent UI
- **App Guard:** Per-application sensitivity multipliers and meeting exclusions (`zoom.exe`, `teams.exe`, `keepassxc.exe`, `1password.exe`) without terminating or modifying third-party processes.
- **Automation Modes:** **Work**, **Strict**, **Meeting**, **Presentation**, **Maximum Privacy**, plus Custom profiles, weekday/overnight schedules, and idle protection (`GetLastInputInfo`).
- **13 Navigation Views:** Overview · Live Monitor · Privacy Radar · Detection Engine · Protection Center · App Guard · Gesture Studio · Automation · Activity Center · Performance · Privacy Center (live self-audit) · Settings · About.

---

## 🚀 Quick Start

1. Download and run **[`AirSign-Setup-2.0.0.exe`](https://github.com/Anuragtiwari-agt/AirSign/releases/download/v2.0.0/AirSign-Setup-2.0.0.exe)** (per-user install to `%LOCALAPPDATA%\Programs\AirSign` — no Administrator privileges required).
2. Complete the **10-step First-Run Wizard** (Privacy overview, camera check, calibration, sensitivity, hotkeys, and initial shield test).
3. Toggle **Protection ON** from **Overview** or use the System Tray / **Quick Shield**.

### Default Global Hotkeys
| Shortcut | Action |
| :--- | :--- |
| `Ctrl + Alt + Shift + P` | Instant Privacy Shield (manual latch) |
| `Ctrl + Alt + Shift + D` | Recover / Dismiss Screen |
| `Ctrl + Alt + Shift + L` | Manual Windows Workstation Lock |
| `Ctrl + Alt + Shift + S` | Pause / Resume Monitoring |

---

## 🔒 Privacy & Security by Design

- **Zero Frame Storage:** Webcam frames exist only in volatile RAM; `0` image/video files are ever saved.
- **Zero Cloud / Zero Network Traffic:** `0` outbound remote sockets; all MediaPipe `.tflite`/`.task` models run locally on CPU and are SHA-256 verified at load.
- **No Keystroke Hooks or Input Blocking:** Uses documented `user32.RegisterHotKey` (never `WH_KEYBOARD_LL` or `BlockInput()`).
- **Honest Platform Boundaries:** Cannot draw over Windows Secure Desktop surfaces (UAC prompts, Lock Screen, `Ctrl+Alt+Del`) or exclusive-fullscreen DirectX/Vulkan/DRM surfaces; gaze and observer orientation are coarse camera estimates, not proof of screen reading.

---

## 📊 Verification & Benchmarks

Measured on Windows 11 x64 (12 logical CPUs, 15.68 GB RAM, `HP Wide Vision HD Camera`):
- **Lint (`ruff check`):** `All checks passed!`
- **Automated Suite (`pytest --cov=airsign`):** **`91 passed`** (`82%` overall statement coverage across 10,138 statements) + First-Run Wizard integration test
- **UI Startup & Navigation:** **`746.4 ms`** cold start, **`0.0%`** idle CPU, **`30.93 ms`** avg page switch, **`35.8 µs`** p50 risk evaluation
- **CPU Vision (`640×480 @ 15 FPS`, worst-case all 3 models):** **`23.98 ms`** p50 latency, **`268.1 MB`** RAM, **`22.5 FPS`** single-thread throughput

---

## 🛠️ Building from Source

```powershell
# 1. Create virtual environment & install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ui]"

# 2. Download SHA-256 verified offline MediaPipe models
.\.venv\Scripts\python.exe scripts\download_models.py

# 3. Run linter and full test suite
.\.venv\Scripts\python.exe -m ruff check src tests demos scripts launch_airsign_v2.py
.\.venv\Scripts\python.exe -m pytest -v

# 4. Launch AirSign 2.0 from source
.\.venv\Scripts\python.exe launch_airsign_v2.py

# 5. Build standalone EXE & Inno Setup 2.0.0 installer
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm packaging\airsign_v2.spec
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\installer_v2.iss
```

---

## 📚 Documentation

- **AirSign 2.0 Release Docs:** [README](docs/v2/release/README.md) · [User Guide](docs/v2/release/USER_GUIDE.md) · [Installation Guide](docs/v2/release/INSTALLATION_GUIDE.md) · [Privacy Policy](docs/v2/release/PRIVACY_POLICY.md) · [Troubleshooting](docs/v2/release/TROUBLESHOOTING.md) · [Changelog](docs/v2/release/CHANGELOG.md) · [Release Notes](docs/v2/release/RELEASE_NOTES.md)
- **AirSign 2.0 QA Reports (`docs/v2/qa/`):** [Test Report](docs/v2/qa/TEST_REPORT.md) · [Performance Report](docs/v2/qa/PERFORMANCE_REPORT.md) · [Security Audit](docs/v2/qa/SECURITY_AUDIT.md) · [False-Positive Report](docs/v2/qa/FALSE_POSITIVE_REPORT.md) · [Detection Accuracy](docs/v2/qa/DETECTION_ACCURACY_REPORT.md) · [Bug Report](docs/v2/qa/BUG_REPORT.md) · [Release Readiness](docs/v2/qa/RELEASE_READINESS.md)
- **AirSign 2.0 Architecture (`docs/v2/`):** 16 design & specification documents

---

<!-- ═══════════════════════════════════════════════════════════════════════════
     FOOTER
     ═══════════════════════════════════════════════════════════════════════════ -->
<div align="center">

<img src="assets/brand/airsign-readme-footer.svg" alt="AirSign Footer" width="100%" />

<br/><br/>

**[⭐ Download Latest Recommended Release (v2.0.0)](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v2.0.0)** · **[Legacy Release (v1.0.0)](https://github.com/Anuragtiwari-agt/AirSign/releases/tag/v1.0.0)** · **[⬆ Back to Top](#top)**

</div>
