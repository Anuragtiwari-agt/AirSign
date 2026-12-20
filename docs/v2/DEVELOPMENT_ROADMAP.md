# AirSign 2.0 — Sequential Development Roadmap

**Document ID:** AS2-RDM-001  
**Version:** 2.0.0-draft  
**Baseline:** Builds cleanly atop shipped **`AirSign v1.0.0`**

---

## 1. Milestone Graph

```mermaid
flowchart LR
    M1["M1: Architecture Refactor\n& Contracts (M)"] --> M2["M2: Tracking, Blink\n& 5 Gestures (L)"]
    M1 --> M3["M3: Storage v2 & Win32\nAdapters (M)"]
    M2 --> M4["M4: Risk Engine v2 &\n9-State FSM (L)"]
    M3 --> M4
    M4 --> M5["M5: v2.0 MVP Shell,\nRadar, App Guard & Quick Shield (XL)"]
    M5 --> M6["M6: Automation, Perf Charts\n& Privacy Center (L)"]
    M6 --> M7["M7: QA, Soak & Release\nPackaging v2.0.0 (L)"]
    M7 -.-> M8["M8: Optional Opt-In\nLocal Re-ID (XL, P2)"]
```

---

## 2. Detailed Implementation Sequence

| Milestone | Scope & Key Deliverables | Depends On | Est. Effort | Exit Gate |
| --- | --- | --- | --- | --- |
| **M1 — Foundation & Pins** | Add & pin `pywin32`, create `tracking/`, `analysis/`, `risk/`, `policy/`, `telemetry/` packages, `v2` DTOs/events, `test_import_boundaries.py`, upgrade `ConfigStore` schema `v2` (+ `v1→v2` migrator) | Planning approval | `2–3 d` | All existing `51` tests + import boundary test green |
| **M2 — Vision & Analysis Upgrades** | Persistent multi-face track IDs + `FaceEntered`/`FaceExited`, blink rate (blinks/min) & eye closure, **Two Fingers**, **Thumbs Up**, **Closed Fist**, **Hand Wave** | M1 | `4–5 d` | Positive/negative unit tests `≥ 90%`; live demo verified on HP webcam |
| **M3 — Storage v2 & Win32 Adapters** | `airsign.db` `v2` schema + `v1→v2` migration, `face_visits`, `daily_rollups`, `perf_samples`, `AS-Storage` async worker, `idle_detector`, `power_monitor`, `display_monitor`, `dpapi_store` | M1 | `3–4 d` | Migration test on real `v1.0.0` DB passes; idle/power/display verified |
| **M4 — Risk Engine v2 & 9-State FSM** | Confidence-weighted scoring, temporal accumulator, threat tiers, contributor explainability, `DEGRADED_SECURITY`, `LOCKED`, `RECOVERY_PENDING` countdown, `policy` module (5 modes + custom) | M2, M3 | `3–4 d` | `≥ 92%` coverage on `risk/` & `policy/`; deterministic scenario matrix green |
| **M5 — Operational v2.0 MVP UI** | Grouped 13-view sidebar shell, upgraded `Overview`, `Live Monitor`, **Privacy Radar**, **App Guard**, **Recovery Countdown** overlay, **Quick Shield** floating widget | M4 | `5–6 d` | End-to-end **v2.0 MVP** demoable on live webcam with 0 blocking UI |
| **M6 — Full v2.0 Features** | **Gesture Studio** (5 gestures + live wave/dwell preview), **Automation** (schedules, idle, external display, custom profiles), **Activity Center** (Face Visits + daily stats), **Performance** (`QPainter` charts), **Privacy Center** (live self-audit) | M5 | `5–6 d` | All 13 pages live with zero mock data; `pytest` UI suite green |
| **M7 — Hardening & Release (`v2.0.0`)** | `qa_benchmark.py` v2 matrix, `pip-audit`, `MH-01`–`MH-06` manual tests, PyInstaller `--onedir` + Inno Setup `AirSign-Setup-2.0.0.exe`, updated docs | M6 | `3–4 d` | Release checklist 100% green |
| **M8 — Optional Local Re-ID (`v2.1` P2)** | Explicit biometric consent modal, DPAPI-encrypted single vector, re-acquire-only matching, instant wipe | M7 | `4–5 d` | Opt-in off by default; legal/UX review signed off |

**Total Estimate:** **~17–22 days to v2.0 MVP (`M1–M5`)** · **~25–32 days to Full `v2.0.0` (`M1–M7`)**.

---

## 3. Cross-Document Consistency Review (Phase 1 Sign-Off Check)
- **Naming consistency:** Canonical 9 FSM states (`IDLE`, `MONITORING`, `DEGRADED_SECURITY`, `SUSPICIOUS`, `PROTECTION_ACTIVE`, `RECOVERY_PENDING`, `LOCKED`, `PAUSED`, `ERROR`) match identically across `SYSTEM_ARCHITECTURE`, `STATE_MACHINE_DESIGN`, `RISK_ENGINE_DESIGN`, `UI_UX_DESIGN`, and `TESTING_STRATEGY`.
- **Epistemic honesty:** All 16 docs consistently distinguish *additional face presence* from *proof of observation*, and *coarse gaze estimate* from *exact eye tracking*.
- **Windows API truthfulness:** No doc assumes universal third-party app blur/pause, DDC/CI brightness, or Secure Desktop overlays.
- **Dependency alignment:** `pywin32` explicitly flagged as *to add & pin in M1*; all other package versions & `.task`/`.tflite` SHA-256 digests match the verified `v1.0.0` `.venv` environment.
- **Upgrade safety:** Both `config.json` (`v1→v2`) and `airsign.db` (`v1→v2`) specify explicit non-destructive backup + migration steps.
- **Re-ID safety:** Strictly off by default, P2 / `M8`, consent-gated, DPAPI-encrypted, never bundled prematurely.
