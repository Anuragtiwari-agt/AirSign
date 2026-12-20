# AirSign — UI/UX Design Specification

**Document ID:** AIRSIGN-UX-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Visual Identity & Design System

AirSign adopts a **Windows 11–inspired dark glassmorphism** aesthetic tuned for a calm, high-trust, commercial cybersecurity desktop product. It avoids noisy neon gamer styling in favor of deep navy depth, crisp hairlines, disciplined spacing, and unmistakable semantic status colors.

### 1.1 Color Tokens (`assets/themes/tokens.json` + QSS)

| Token | HEX / RGBA | Usage |
| --- | --- | --- |
| `--bg-canvas` | `#070B16` | Main window outer frame & deep base |
| `--bg-sidebar` | `rgba(11, 18, 36, 0.88)` | Navigation rail surface (frosted over Mica/Acrylic when Win11) |
| `--bg-card` | `rgba(17, 26, 48, 0.72)` | Glassmorphism rounded cards (`12px` radius) |
| `--bg-card-hover` | `rgba(24, 36, 66, 0.82)` | Interactive card hover / selected surface |
| `--bg-elevated` | `#162038` | Popovers, dropdowns, modals, tooltips |
| `--border-glass` | `rgba(148, 163, 184, 0.14)` | Subtle 1 px glass card borders |
| `--border-focus` | `rgba(34, 211, 238, 0.55)` | Active inputs, keyboard focus ring |
| `--accent-cyan` | `#22D3EE` | Primary interactive accent, toggles, active nav indicator, brand highlight |
| `--accent-cyan-soft` | `rgba(34, 211, 238, 0.12)` | Active nav pill fill, badge tint |
| `--status-safe` | `#10B981` | Armed / monitoring / safe indicator (Emerald Green) |
| `--status-safe-soft` | `rgba(16, 185, 129, 0.14)` | Safe status pill background |
| `--status-warn` | `#F59E0B` | Warning / low light / hotkey conflict (Amber) |
| `--status-threat` | `#EF4444` | Shoulder surfer / active threat / protected lock (Crimson Red) |
| `--status-threat-soft` | `rgba(239, 68, 68, 0.15)` | Threat pill background |
| `--status-paused` | `#64748B` | Disabled / paused / camera off |
| `--text-primary` | `#F1F5F9` | Headings, values, primary labels (contrast > 14:1 on `#070B16`) |
| `--text-secondary` | `#94A3B8` | Subtitles, descriptions (contrast > 5.8:1) |
| `--text-muted` | `#64748B` | Hints, timestamps, inactive metadata |

### 1.2 Typography & Spacing
- **Font Family:** `Segoe UI Variable` (Windows 11 native), fallback `Segoe UI`, `Inter`, `sans-serif`.
- **Monospace (telemetry, hotkeys, angles):** `Cascadia Mono`, fallback `Consolas`.
- **Type Scale:**
  - Page Title: `22px` SemiBold (`-0.3px` tracking)
  - Section Title / Card Header: `14px` SemiBold
  - Hero KPI Value: `28px` Bold (tabular numerals)
  - Body Text: `13px` Regular
  - Caption / Badges: `11px` Medium (uppercase labels `0.6px` tracking)
- **Spacing System:** `4px` base grid (`4 / 8 / 12 / 16 / 20 / 24 / 32 px`).
- **Corner Radii:** Window `12px` (DWM native on Win11), Cards `12px`, Buttons/Inputs `8px`, Badges/Pills `999px` (full capsule).
- **Motion:** Subtle `150–200 ms` `QEasingCurve.OutCubic` transitions for tab indicator, overlay fade-in, toggle thumbs, and risk gauge sweep. Respects Windows `SystemParametersInfo(SPI_GETCLIENTAREAANIMATION)` reduced-motion preference.

---

## 2. Application Window Shell

- **Default Window Size:** `1220 × 760 px` (minimum `1020 × 660 px`).
- **Layout Structure:**
  - **Custom Title Bar (40 px):** Minimal AirSign mark + title + live protection status dot pill (`ARMED` / `PAUSED` / `PROTECTED`) on left; Windows-native minimize, maximize, close (to tray) buttons on right.
  - **Left Navigation Rail (220 px fixed, collapsible to 64 px icon rail at narrow width):**
    - Dashboard
    - Live Monitor
    - Detection Settings
    - Protection Settings
    - Gestures & Hotkeys
    - Activity History
    - General Settings
    - About
    - Footer compact card: **Quick Shield Toggle** + current CPU / FPS mini readout + Camera LED dot.
  - **Main Content Area:** Scrollable container with `24px` padding and max readable width for forms (`920px`).

```
+-----------------------------------------------------------------------+
| [AirSign Mark] AirSign  • Armed        [_] [□] [×]                    |
+----------------+------------------------------------------------------+
|  Dashboard     |  Dashboard                            [Pause] [Lock] |
|  Live Monitor  |  +------------------------+  +---------------------+ |
|  Detection     |  |  SHIELD STATUS (Hero)  |  |  LIVE RISK GAUGE    | |
|  Protection    |  |  ● Armed & Protecting  |  |     012 / 100       | |
|  Gestures      |  |  No extra faces seen   |  |  [====--------]     | |
|  History       |  +------------------------+  +---------------------+ |
|  General       |  +-----------+ +-----------+ +-----------+ +-------+ |
|  About         |  | Primary   | | Gaze Dir  | | Extra     | | CPU / | |
|                |  | Present   | | CENTER    | | Faces: 0  | | 15fps | |
| -------------- |  +-----------+ +-----------+ +-----------+ +-------+ |
| [●] Shield ON  |  +-------------------------------------------------+ |
| Cam 0 • 11%CPU |  | Recent Privacy Events              [View All →] | |
+----------------+--+-------------------------------------------------+--+
```

---

## 3. Page-by-Page Specifications

### 3.1 Dashboard
- **Hero Shield Card:** Large status ring (Green/Amber/Red/Grey), human-readable state headline, active threat reason badge, and primary action buttons (`Pause Shield` / `Resume Shield`, `Protect Screen`, `Lock PC`).
- **Risk Meter Card:** Radial arc gauge (`0–100`) with cyan/amber/red threshold ticks showing smoothed risk score + micro breakdown bars (`Extra Face`, `Absence`, `Gaze`, `Gesture`).
- **KPI Strip (4 rounded glass cards):**
  1. Primary User (`Present` / `Grace 0.8s` / `Absent`)
  2. Head Pose & Gaze (`CENTER`, `LEFT`, etc. + live yaw/pitch degrees)
  3. Extra Faces (`0` green / `1+` red pulse)
  4. Engine Health (`FPS`, `CPU %`, `Camera Quality`)
- **Quick Profile Switcher:** Segmented pill control (`Relaxed` | `Balanced` | `Strict` | `Custom`).
- **Recent Activity List:** Last 5 events with severity icon, timestamp, reason, and action taken; `View All →` navigates to Activity History.

### 3.2 Live Monitor
- **Live Camera Canvas (centered, 16:9 / 4:3 rounded container, mirrored by default):**
  - Strictly **active only while this page is visible and window is not minimized** — shows clean paused state banner if camera is off.
  - **Overlay Layer Toggles (compact bottom toolbar):**
    - `[✓] Face Boxes` (cyan box for Primary User, red box + warning label for Extra Face)
    - `[✓] Gaze / Head Axes` (3D RGB coordinate triad projected from nose bridge + direction pill)
    - `[ ] Hand Landmarks` (21-point skeleton + dwell ring around wrist when open palm detected)
    - `[✓] Metrics HUD` (FPS, inference ms, luminance, face confidence)
- **Side Diagnostic Panel (260 px):**
  - Camera selector dropdown + `Reconnect` button.
  - Real-time numeric angles (`Yaw`, `Pitch`, `Roll` bars with threshold markers so users visually understand why gaze triggers!).
  - **`Calibrate Neutral Gaze (3s)`** button with inline countdown overlay.
  - **`Re-acquire Primary User`** button.
  - Privacy note badge: *"Local preview only — frames are never recorded."*

### 3.3 Detection Settings
- **Card 1 — Face Detection & Tracking:** Enable toggle, minimum confidence slider (`0.40–0.90`), extra-face sensitivity / minimum relative area slider (`5%–80%`), persistence frames stepper (`1–10`), `Instant Overlay on Extra Face` toggle, absence grace timeout slider (`0.5–10.0 s`).
- **Card 2 — Gaze & Head Orientation:** Enable toggle, attention timeout slider (`0.5–15.0 s`), independent threshold sliders for Left/Right Yaw and Up/Down Pitch, hysteresis margin, optional `Iris Refinement (Experimental)` toggle with honest glasses/low-light note, `Run 3s Calibration` CTA.
- **Card 3 — Camera & Power Profile:** Device dropdown, resolution (`480×360` / `640×480` / `1280×720`), target FPS cap, mirror preview toggle, `Treat covered camera as away` toggle, Power Profile cards (`Eco`, `Balanced`, `Performance`).

### 3.4 Protection Settings
- **Card 1 — Response Matrix Table:** Clean row-per-trigger selector (`Notify Only` | `Dim Screen` | `Privacy Overlay` | `Lock Windows`) for:
  - Risk Warning
  - Extra Face Detected
  - Primary User Absent
  - Gaze Away
  - Open Palm Gesture
- **Card 2 — Overlay & Dimming Appearance:** Dim opacity slider (`20%–95%`) with **live mini preview**, `Click-through warning dim` toggle, Overlay style (`Minimal Shield`, `Frosted Navy`, `Opaque Black`), `Show trigger reason on overlay` toggle, `Auto-restore when safe` toggle + `Min Hold` / `Clear Hold` sliders, `Extended away auto-lock` toggle + duration.
- **Card 3 — Application Policy Rules:** Mode selector (`Always Protect` | `Only Strict Apps` | `Pause on Excluded Apps`), editable chip/list manager for **Strict Apps** (e.g., password managers, terminals) and **Excluded Apps** (e.g., Zoom, Teams) with `Pick Running App…` helper button.

### 3.5 Gesture & Hotkey Settings
- **Card 1 — Open-Palm Privacy Gesture:** Enable toggle, sensitivity segmented selector (`Low` | `Medium` | `High`), mapped action dropdown (`Overlay` | `Dim` | `Lock`), dwell duration slider, cooldown slider, optional animated wireframe/icon cue showing proper palm distance & orientation.
- **Card 2 — Global Hotkeys:** Interactive key-capture rows for:
  - Panic Privacy Overlay
  - Instant Windows Lock
  - Pause / Resume Shield
  - Dismiss Soft Overlay
  - Displays live registration status badge (`Active` green / `Conflict` amber with explanation / `Unbound` grey). Includes `Reset Defaults` button.

### 3.6 Activity History
- **Summary Strip:** Today's metrics (`Extra Faces`, `Gaze Aways`, `Palm Triggers`, `Protections`).
- **Filter Toolbar:** Search box, Event Type dropdown, Severity pills, Date Range selector (`Today`, `7 Days`, `30 Days`, `All`), `Export CSV / JSON` menu, `Clear History` danger button (confirmation dialog).
- **Paginated Data Table:** Timestamp | Severity Badge | Event | Trigger | Risk Score | Action | Active App (exe only) | Duration. Clicking a row expands a clean detail drawer showing structured `metadata_json`.

### 3.7 General Settings
- Startup & Tray behavior (`Launch at Windows sign-in`, `Start minimized`, `Minimize to tray on close`, `Auto-arm on launch`, `Auto-resume after unlock`).
- Notifications (`Enable toasts`, `Quiet / DND mode`).
- Data & Privacy (`Retention period`, `Open data folder`, `Export/Import config`, `Reset all settings`, `Re-run Onboarding Wizard`).
- Diagnostics (`Log level`, `Open logs folder`).

### 3.8 About Page
- AirSign logo lockup, version, build date, offline verification badge (`0 Network Dependencies`).
- Local AI Model Inventory table (model name, size, SHA-256 verification badge: `Verified` / `Missing`).
- Open-source licenses list (PySide6, OpenCV, MediaPipe, NumPy, pywin32).
- Honest Limitations disclosure card (Secure Desktop, exclusive fullscreen games, webcam lighting/angle constraints).

---

## 4. Fullscreen Privacy Overlay Design

Shown across **all connected monitors** when `PROTECTED`:
- Deep navy canvas (`#070B16` with subtle radial vignette toward `#0D1B34` — zero desktop pixel leakage).
- Centered frosted glass shield card:
  - Subtle pulsing AirSign emblem (red when threat active, cyan when manually latched).
  - Headline: **`Screen Protected`** (or `Manual Privacy Lock`).
  - Optional reason pill (toggleable for discretion in cafés! e.g. `Additional viewer detected` or hidden as generic `Shield Active`).
  - Clean hint: `Press Ctrl+Alt+Shift+D or click Unlock to resume` (with subtle `Unlock` button and `Lock PC` secondary button).
  - Secondary monitors display a calm, matching minimal AirSign lock mark (no redundant buttons cluttering side screens).

---

## 5. System Tray Menu & Icon States

- **Tray Icon Variants (16/20/24/32 px crisp vector cuts):**
  - Emerald dot / ring: `MONITORING`
  - Amber: `WARNING` / `RECONNECTING`
  - Red: `PROTECTED`
  - Slate grey: `PAUSED` / `DISABLED`
- **Context Menu:**
  - Status header (disabled item): `AirSign — Armed (Risk 8%)`
  - `Open Dashboard` (bold, default double-click action)
  - Separator
  - `Pause Shield` / `Resume Shield`
  - `Protect Screen Now` (`Ctrl+Alt+Shift+P`)
  - `Lock Windows Now` (`Ctrl+Alt+Shift+L`)
  - Separator
  - `Profile` ▸ `Relaxed` / `Balanced` / `Strict`
  - `Live Monitor`
  - Separator
  - `Quit AirSign`

---

## 6. First-Run Onboarding Wizard (4 Compact Steps)

1. **Welcome & Offline Privacy Pledge:** Short statement — all CV runs locally on CPU, zero frames saved, zero internet calls.
2. **Camera Check:** Select webcam, confirm live preview works & luminance looks healthy.
3. **Neutral Gaze Calibration (Optional / Skippable):** 3-second "Look naturally at the center of your screen" countdown.
4. **Quick Protection Check:** Confirm default hotkeys (flagging any conflicts) + choose initial profile (`Balanced` recommended) → `Launch AirSign`.

---

## 7. Accessibility & Polish Checklist
- Every icon-only button has an accessible name and tooltip.
- All text meets WCAG AA contrast (`≥ 4.5:1` for body text, `≥ 3:1` for large headings/UI components).
- Full keyboard navigation (`Tab` order, visible cyan focus ring, `Enter`/`Space` activation).
- Semantic status is **never communicated by color alone** (always paired with icon shape + text label).
- Supports Windows Display Scaling at `100%`, `125%`, `150%`, `175%`, and `200%` without clipped widgets or blurry bitmaps (SVG icons everywhere).
