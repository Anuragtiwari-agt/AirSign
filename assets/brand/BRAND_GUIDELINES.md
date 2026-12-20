# AirSign Brand Guidelines — Shutter Frame

**Approved Direction:** Concept B — **Shutter Frame**  
**Concept:** A rounded optical viewfinder bracket and watchful iris dot meet a solid 45° privacy shield gliding across the frame — expressing *local webcam gaze + instant anti-shoulder-surfing protection* with zero padlock/eyeball clichés.

---

## 1. Master Assets

| Asset | Path | Usage |
| --- | --- | --- |
| Windows EXE / Taskbar Icon | `assets/brand/airsign.ico` | Embedded in `AirSign.exe` (`16`–`256 px` multi-size ICO) |
| App Icon Tile SVG | `assets/brand/airsign-app-icon.svg` | Rounded dark navy tile (`rx=54`), white bracket, cyan shutter & iris |
| PNG Icon Set | `assets/brand/png/airsign-app-icon-*.png` | `16, 24, 32, 48, 64, 128, 256, 512 px` |
| Symbol (Dark UI) | `assets/brand/airsign-symbol-color-dark.svg` | Sidebar, splash, About, overlay emblem |
| Symbol (Light UI) | `assets/brand/airsign-symbol-color-light.svg` | Documentation, light surfaces |
| Symbol (Mono) | `airsign-symbol-{black,white,mono-cyan}.svg` | Single-colour print, watermark, badges |
| Horizontal Lockups | `assets/brand/airsign-lockup-horizontal-{dark,light,black,white}.svg` | README header, website nav, docs |
| Stacked Lockups | `assets/brand/airsign-lockup-stacked-{dark,light}.svg` | Splash screens, installers, social tiles |
| System Tray States | `assets/brand/tray/airsign-tray-{safe,warning,danger,paused,accent}.svg` | Live status tray icons |

---

## 2. Official Color Palette

| Role | Name | HEX | Usage |
| --- | --- | --- | --- |
| Base / Tile | Deep Navy | `#0B1120` | Primary background, app icon tile |
| Surface | Slate Navy | `#111C2E` | Glass cards, popovers, tray menus |
| Primary Brand | Air Cyan | `#55C8FF` | Shutter pane, iris dot, interactive highlights |
| Light Frame | Ice White | `#F2F6FC` | Viewfinder bracket & wordmark on dark surfaces |
| Status: Safe | Emerald | `#36D99A` | Dynamic monitoring/protected-safe indicator |
| Status: Warning | Amber | `#F3BD59` | Suspicious risk / calibration / conflict |
| Status: Threat | Coral Red | `#FF5D6C` | Active shoulder-surfer / threat / overlay alert |
| Status: Paused | Cool Slate | `#93A4BA` | Paused / disabled / offline |

> **Light-background accent:** Use `#0284C7` for the shutter pane & iris dot on pure white surfaces to preserve strong contrast.

---

## 3. Clear Space & Minimum Size
- **Clear space:** Keep at least `1 × iris diameter` (`~20%` of symbol width) clear around every side.
- **Minimum size:** Symbol `16 × 16 px` (verified in Windows tray & ICO); horizontal lockup `120 px` wide.
- **Wordmark:** Custom vector geometric sans (`AIRSIGN`) — zero font dependency.

## 4. Do / Don't
- **Do** shift only the *shutter + iris accent colour* for live system status (`#36D99A`, `#F3BD59`, `#FF5D6C`, `#93A4BA`).
- **Do** use the dark rounded tile (`airsign-app-icon.svg` / `airsign.ico`) on cluttered Windows desktops and taskbars.
- **Don't** rotate, skew, stretch, add heavy drop shadows/glows, or split the iris dot from the viewfinder bracket.
- **Don't** place `#55C8FF` on pure white without switching to `#0284C7` or the black master.
