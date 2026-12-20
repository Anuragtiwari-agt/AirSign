# AirSign 2.0 — Product Requirements Document

**Document ID:** AS2-PRD-001  
**Version:** 2.0.0-draft  
**Status:** Planning Complete — Pending Implementation Approval  
**Baseline Shipped Version:** AirSign `v1.0.0` (Windows x64, PyInstaller + Inno Setup 6)  
**Product Name:** **AirSign — AI-Powered Webcam Privacy & Shoulder-Surfing Protection System**

---

## 1. Product Vision & Evolution from v1.0.0

AirSign `v1.0.0` proved that an offline, CPU-only Windows desktop privacy shield built on MediaPipe Tasks and PySide6 works reliably (`0.71%–3.32%` avg CPU on 12 logical cores, `0` outbound network sockets, `0` saved frames, `51/51` automated tests).

**AirSign 2.0** evolves this foundation from a single-screen utility into a **complete, modular, commercial-grade Windows privacy protection suite** featuring:
- Multi-signal, confidence-weighted temporal **Risk Engine** with a **Degraded-Security** state.
- Expanded **5-gesture library** (`Open Palm`, `Two Fingers`, `Thumbs Up`, `Closed Fist`, `Hand Wave`) with configurable cooldowns and visual previews.
- **Smart Automation Modes** (`Work`, `Meeting`, `Strict`, `Presentation`, `Maximum Privacy`, `Custom`), idle protection, scheduled monitoring, external display detection, and a floating **Quick Shield** widget.
- Dedicated **Privacy Radar**, **App Guard**, **Performance** live telemetry/graphs, and **Privacy Center** audit pages across a refined **13-view** Windows 11 dark glassmorphism interface.
- Optional, strictly **opt-in local face re-identification** (disabled by default, clearly gated behind biometric consent).

---

## 2. Core Honesty Principles & Epistemic Boundaries

Every product claim, UI label, and policy rule in AirSign 2.0 **must** respect two technical truths:

1. **Second Face Presence ≠ Proof of Screen Observation:** An ordinary RGB webcam detects *another face entering the camera's field of view* (`ADDITIONAL_FACE_PRESENT`), which indicates *potential visual exposure* — NOT proof that the person is looking at or reading the user's screen.
2. **Estimated Gaze Direction ≠ Accurate Eye Tracking:** Standard 480p–720p consumer webcams lack infrared corneal-reflection hardware. AirSign produces a *coarse attention estimate* combining 3D head orientation (`FaceLandmarker`) with optional normalized iris displacement — NOT pixel-accurate screen fixation tracking.

---

## 3. Target Users & Jobs-to-be-Done

| Persona | Primary Environment | Core Jobs-to-be-Done | Key Modes |
| --- | --- | --- | --- |
| **Hybrid / Remote Professional** | Cafés, airports, trains, co-working spaces | Fast potential-observer shielding, quiet tray operation, instant recovery | `Work`, `Strict` |
| **Engineer / Security Analyst** | Shared offices, open floorplans | Instant gesture shield, strict app rules for terminals/password managers, full privacy auditability | `Work`, `Maximum Privacy` |
| **Presenter / Remote Worker** | Zoom/Teams calls, projector/external displays | Automatic pause during meetings/screen sharing, safe external display awareness | `Meeting`, `Presentation` |
| **Student / Researcher** | Libraries, lecture halls | Low battery draw, idle auto-shield, glance-away dimming | `Work` (Eco) |

---

## 4. Product Scope: Operational MVP vs Full v2.0

| Tier | Milestone | Key Capabilities |
| --- | --- | --- |
| **v2.0 MVP (P0)** | `M1–M4` | Upgraded `v2` core contracts & event bus, `RiskEngine` v2 with temporal accumulation & `DEGRADED_SECURITY`, `Recovery Countdown`, `Privacy Radar`, `App Guard`, 3 new gestures (`Two Fingers`, `Thumbs Up`, `Closed Fist`), `Work` / `Meeting` / `Strict` modes, `Idle Protection`, `Quick Shield` floating widget, upgraded SQLite schema (`v2` migration) |
| **v2.0 Full (P1)** | `M5–M7` | `Hand Wave` temporal gesture, `Presentation` / `Maximum Privacy` / `Custom` profiles, `Scheduled Monitoring`, `External Display` hot-plug automation, `Performance` live charts, `Privacy Center` live audit, full 13-page UI polish, updated Inno Setup installer |
| **v2.0 Optional / Experimental (P2)** | `M8` | Opt-in local face re-identification (DPAPI-protected local embedding; **disabled by default** pending legal/UX review), optional desktop-blur overlay mode (with explicit privacy warning if screen snapshot is enabled) |

### Explicit Non-Goals
- Cloud inference, cloud sync, crash telemetry, or remote alerting.
- Universal pausing/blurring of arbitrary third-party Windows applications (no such OS API exists).
- Drawing over Windows Secure Desktop (`winlogon`, UAC prompts, Ctrl+Alt+Del) or guaranteed coverage of exclusive-fullscreen DirectX/Vulkan games.
- Anti-tamper kernel drivers or enterprise MDM management in `v2.0`.
- Default-on biometric facial recognition.

---

## 5. High-Level Functional Requirement Domains

| Domain | Prefix | Requirements Summary |
| --- | --- | --- |
| Advanced Vision Engine | `VIS2` | Multi-face + entry/exit tracking, calibration, face direction, head pose, coarse gaze, blink & eye closure, lighting, obstruction, disconnect recovery, confidence, smoothing, opt-in local re-ID |
| Intelligent Privacy Engine | `RSK2` | Multi-signal weighted risk scoring, temporal accumulation, false-positive reduction, threat tiers, sensitivity levels, persistence, auto-recovery, `DEGRADED_SECURITY`, manual override |
| Protection Engine | `PRT2` | Fullscreen overlay, multi-monitor sync, screen dimming, opt-in Windows lock, app-specific policies, emergency lock, recovery countdown, safe shutdown, failure fallback |
| Gesture System | `GST2` | Open palm, two fingers, thumbs up, closed fist, hand wave; cooldowns; preview; manual override |
| Smart Automation | `AUT2` | Startup integration, idle protection, 5 preset modes + Custom profiles, scheduled monitoring, external display detection, Quick Shield floating widget |
| Analytics & Telemetry | `ANL2` | Event timeline, daily stats, monitoring duration, activation counts, confidence stats, CPU/RAM/latency, performance graphs |
| Privacy Center | `PRV2` | Local processing summary, live webcam access state, storage inspector, retention config, clear history, no-frame/no-cloud proofs, interactive privacy audit |
| Desktop UI (13 Views) | `UI2` | Overview, Live Monitor, Privacy Radar, Detection Engine, Protection Center, App Guard, Gesture Studio, Automation, Activity Center, Performance, Privacy Center, Settings, About |

Detailed per-feature acceptance criteria, performance budgets, failure scenarios, test cases, dependencies, and complexity ratings are defined in [FEATURE_SPECIFICATION.md](FEATURE_SPECIFICATION.md).

---

## 6. Key Success Metrics (KPIs)

| Metric | Target | Measurement Source |
| --- | --- | --- |
| Automated test pass rate | `100%` (unit + integration + scenario) | `pytest` CI gate |
| Core domain coverage (`core`, `risk`, `vision` logic) | `≥ 88%` statement coverage | `pytest-cov` |
| Balanced CPU (`640×480 @ 15 fps`) | `≤ 8%` avg (12-core baseline: `2.1%` v1) | `qa_benchmark.py` |
| Eco CPU (`480×360 @ 10 fps`) | `≤ 4%` avg (12-core baseline: `0.71%` v1) | `qa_benchmark.py` |
| Live GUI RSS ceiling | `≤ 420 MB` (v1 measured `383.9 MB`) | `psutil` soak test |
| False positive protection activations (solo work, 1 hr) | `0` unintended overlays/locks | Manual field test |
| Outbound network sockets | **`0`** | `net_connections()` + Firewall block test |
| Saved webcam frame files | **`0`** | `%LOCALAPPDATA%\AirSign` recursive audit |

---

## 7. Major Assumptions & Constraints
- Target OS: **Windows 11 x64** primary, **Windows 10 22H2 x64** supported (graceful DWM fallback).
- Python **3.12.x** (3.11+ compatible) with pinned packages verified from `v1.0.0` (`mediapipe==0.10.35`, `numpy==2.1.3`, `opencv-contrib-python==5.1.0.95`, `PySide6-Essentials==6.12.1`, `psutil==7.2.2`, plus `pywin32>=308` added for v2.0).
- Standard user permissions (`PrivilegesRequired=lowest`); no Administrator elevation required.
- Seamless backward-compatible upgrade path from `v1.0.0` `config.json` and `airsign.db`.
