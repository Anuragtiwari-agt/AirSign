# AirSign 2.0 — UI/UX Design Specification

**Document ID:** AS2-UX-001  
**Version:** 2.0.0-draft  
**Design System:** Windows 11 Fluent–Inspired Dark Glassmorphism (**Shutter Frame** Brand Identity)

---

## 1. Visual Identity Tokens (Carried Forward from v1.0.0)

| Token | Value | Usage |
| --- | --- | --- |
| Primary Background | `#0B1120` | Outer canvas, Quick Shield base, icon tile |
| Secondary Background | `#111C2E` | Sidebar, popovers, dropdowns, chart grid |
| Glass Card Surface | `rgba(17, 28, 46, 0.74)` | Rounded cards (`14px` radius, `1px` border `rgba(147,164,186,0.16)`) |
| Primary Accent | `#55C8FF` | Active nav, toggles, interactive highlights, `Shutter Frame` shutter/iris |
| Success / Safe | `#36D99A` | `MONITORING`, verified badges, safe ring |
| Warning / Degraded | `#F3BD59` | `SUSPICIOUS`, `DEGRADED_SECURITY`, hotkey conflicts |
| Danger / Active Threat | `#FF5D6C` | `PROTECTION_ACTIVE`, additional-face alert, emergency lock |
| Primary Text | `#F2F6FC` | Headings, values (contrast > 14:1) |
| Secondary Text | `#93A4BA` | Subtitles, labels (contrast > 5.8:1) |
| Typography | `Segoe UI Variable` / `Segoe UI` | Tabular numerals for KPIs & latency; `Cascadia Mono` for hotkeys |

---

## 2. Application Shell & 13-View Navigation

Sidebar (`236 px`, grouped cleanly into 4 semantic sections so 13 views never feel cluttered!):

```text
[Shutter Frame] AirSign v2.0
──────────────────────────────
MONITOR
  1. Overview
  2. Live Monitor
  3. Privacy Radar
──────────────────────────────
CONFIGURE
  4. Detection Engine
  5. Protection Center
  6. App Guard
  7. Gesture Studio
  8. Automation
──────────────────────────────
INSIGHTS
  9. Activity Center
 10. Performance
 11. Privacy Center
──────────────────────────────
SYSTEM
 12. Settings
 13. About
──────────────────────────────
[●] Work • 2.1% CPU • 15 FPS
```

**Top Bar (`48 px`):** Live state pill (`MONITORING` / `SUSPICIOUS` / `PROTECTED` / `DEGRADED` / `PAUSED`), active Mode selector pill (`Work ▾`), Camera status pill, Notifications bell (unread badge), Quick Shield toggle button, Settings shortcut, Window controls (`_`, `□`, `×` to tray).

---

## 3. Page-by-Page Specifications (13 Views)

| # | Page | Core Elements & Real Data |
| --- | --- | --- |
| 1 | **Overview** | Hero Shield ON/OFF card, live Threat Score arc + top contributor pill, Quick Mode pills (`Work`/`Meeting`/`Strict`), 6 KPIs (Faces, Primary, Gaze, Camera, CPU%, Duration), Recent Activity (last 5) |
| 2 | **Live Monitor** | Local preview with **Show/Hide toggle**, layer checkboxes (Face Boxes, Potential Observer label, Gaze Vector, Blinks/EAR, Hand Skeleton, HUD), camera selector, 3 s calibration bar |
| 3 | **Privacy Radar** | Stylized 2D polar/spatial radar visualizing **approximate** camera FOV cone (`~70°`), calibrated primary anchor, ephemeral additional-face track blips (*labeled "Potential Observer"*), live **Entry/Exit feed**, and Risk Contributor breakdown bars |
| 4 | **Detection Engine** | Face confidence, extra-face size/delay, gaze yaw/pitch thresholds, away timeout, blink grace, eye-closure option, lighting/obstruction policy, FPS, resolution, power profile, **Calibration Manager**, **Optional Local Re-ID toggle** (off by default, consent modal) |
| 5 | **Protection Center** | Overlay master toggle, style selector (`Frosted Navy`/`Minimal Dark`/`Opaque Black`), discretion mode, dimming toggle & opacity preview, **Recovery Countdown** duration, explicit opt-in Auto-Lock toggle + warning, emergency hotkey |
| 6 | **App Guard** | Interactive rule table (`Process`, `Policy`: `ALWAYS`/`STRICT`/`EXCLUDE`/`MODE`, `Profile Override`), `Pick Running App` helper, honest note explaining no universal third-party app blur API |
| 7 | **Gesture Studio** | All 5 gestures (**Open Palm**, **Two Fingers**, **Thumbs Up**, **Closed Fist**, **Hand Wave**) with individual enable toggle, mapped action, sensitivity, dwell/cooldown sliders, **live dwell/velocity preview**, plus all global hotkey capture rows (`ACTIVE`/`CONFLICT`) |
| 8 | **Automation** | 5 built-in mode cards + **Custom Profile Builder** (save/rename/delete), **Idle Protection** rule, **Scheduled Monitoring** weekday/time table, **External Display** auto-switch rule, **Quick Shield** widget preferences |
| 9 | **Activity Center** | Daily stats strip, searchable/filterable SQLite timeline (`Category`, `Threat Level`, `Date`), expandable row detail, **Face Visits** tab, CSV export, Clear History |
| 10 | **Performance** | Custom `QPainter` live rolling charts (5-min window): **CPU %**, **RAM MB**, **Inference Latency (p50/p95 ms)**, **Camera FPS**, plus dropped/skipped frame counters & thread health table |
| 11 | **Privacy Center** | Local-only processing badges, live webcam LED/access state, storage size breakdown, retention control, Clear History, **Run Privacy Self-Audit** button (media scan + network socket check + model SHA-256) with PASS/WARN checklist |
| 12 | **Settings** | Startup (HKCU opt-in), minimize-to-tray, auto-arm, notifications/quiet mode, theme accent density, Open Data Folder, Export/Import `config.json`, Reset Defaults |
| 13 | **About** | **Shutter Frame** lockup, `v2.0.0`, SHA-256 model table, pinned library licenses, honest limitations disclosure |

---

## 4. Quick Shield Floating Widget
- Compact frameless pill (`188 × 46 px`), draggable, optional screen-edge snap, translucent navy glass (`rgba(11,17,32,0.86)`), `WA_ShowWithoutActivating`.
- Contents: Dynamic **Shutter Frame** dot + numeric Risk (`04`) + **Shield** button + **Pause** button + **Mode** chevron menu. Persists `(x, y)` coordinates safely within active virtual desktop bounds (clamped on display disconnect!).

## 5. Accessibility & Motion
- `150–200 ms` `OutCubic` transitions respecting Windows reduced-motion setting (`SPI_GETCLIENTAREAANIMATION`).
- WCAG AA contrast (`≥ 4.5:1`), full keyboard tab order, accessible names on all icon-only buttons, semantic status always paired with icon + text (never color alone).
- Honest copy everywhere: *"Potential observer detected"* (never *"Spy confirmed"*) and *"Coarse gaze estimate"* (never *"Exact eye tracker"*).
