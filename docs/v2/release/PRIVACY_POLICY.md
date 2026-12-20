# AirSign 2.0 — Privacy Policy

**Effective Date:** 2026-12-20

AirSign 2.0 is designed around strict **privacy by design**.

## 1. Local-Only Processing
All computer vision processing (face detection, landmark extraction, head orientation, blink estimation, and hand gesture recognition) runs strictly on your local CPU using bundled MediaPipe models verified via SHA-256.

## 2. Zero Frame & Video Storage
Webcam frames exist solely in volatile memory during inference and optional live preview. AirSign **never** writes, records, screenshots, caches, or transmits images or video frames.

## 3. Zero Network Traffic & Zero Telemetry
AirSign contains no analytics SDKs, no crash uploaders, no advertising identifiers, and makes zero outbound network requests after installation.

## 4. Minimal Local Data Stored
Data is stored exclusively in `%LOCALAPPDATA%\AirSign\`:
- `automation_v2.json` — mode presets, schedules, and explicit permission toggles.
- `calibration_v2.json` — numeric face anchor box, neutral head angles, and lighting summary.
- `onboarding_v2.json` — first-run completion flag.
- `airsign_v2.db` — abstract event metadata (timestamp, category, threat level, action, short description). **Window titles and credentials are never stored.**
- `logs\` — diagnostic text logs with zero frame content.

## 5. Permissions
- **Camera:** Accessed only while protection is actively running; paused during `Pause` and `Win+L`.
- **Standard User Rights Only:** No Administrator rights, kernel drivers, DLL injection, `BlockInput()`, or global keystroke hooks (`WH_KEYBOARD_LL`).
- **Explicit Auto-Lock Consent:** Automatic Windows locking is disabled by default and requires explicit user opt-in.

## 6. Deleting Your Data
Click **Clear Event History** inside **Privacy Center**, or choose **NO** when asked to preserve data during uninstallation to remove `%LOCALAPPDATA%\AirSign\` completely.
