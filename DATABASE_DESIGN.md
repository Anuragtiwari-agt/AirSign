# AirSign — Database & Configuration Storage Design

**Document ID:** AIRSIGN-DB-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Storage Strategy (Hybrid Local-Only)

AirSign splits local persistence into two clean, purpose-built offline stores located under `%LOCALAPPDATA%\AirSign\`:

| Store | File | Format | Purpose | Write Pattern |
| --- | --- | --- | --- | --- |
| **User Configuration** | `config.json` (+ `config.json.bak`) | UTF-8 JSON (schema-versioned) | Settings, calibration offsets, profiles, hotkeys, protected app rules | Infrequent, atomic write (`tmp` + `fsync` + `os.replace`) |
| **Activity & Telemetry Log** | `airsign.db` | SQLite 3 (WAL mode) | Privacy event history, state transitions, session summaries, app health metrics | High-frequency, batched async writes via `AirSign-Storage` thread |

> **Zero-Biometric / Zero-Image Invariant:** Neither `config.json` nor `airsign.db` ever stores webcam images, video frames, screenshots, facial landmarks arrays, face embeddings, or unredacted window titles.

---

## 2. Configuration File Design (`config.json`)

### 2.1 Complete Schema (v1)

```json
{
  "schema_version": 1,
  "general": {
    "launch_at_startup": false,
    "start_minimized_to_tray": true,
    "minimize_to_tray_on_close": true,
    "auto_arm_on_startup": true,
    "auto_resume_after_unlock": true,
    "notifications_enabled": true,
    "quiet_mode": false,
    "onboarding_completed": false,
    "theme": "dark_glass",
    "power_profile": "balanced",
    "retention_days": 30,
    "log_level": "INFO"
  },
  "camera": {
    "device_index": 0,
    "device_name": "",
    "width": 640,
    "height": 480,
    "target_fps": 15,
    "mirror_preview": true,
    "treat_covered_as_away": false
  },
  "detection": {
    "profile": "balanced",
    "face_enabled": true,
    "face_min_confidence": 0.60,
    "extra_face_min_confidence": 0.55,
    "extra_face_relative_area": 0.20,
    "extra_face_confirm_frames": 3,
    "extra_face_instant": true,
    "absence_grace_s": 1.5,
    "gaze_enabled": true,
    "gaze_timeout_s": 3.0,
    "yaw_left_deg": -28.0,
    "yaw_right_deg": 28.0,
    "pitch_down_deg": -22.0,
    "pitch_up_deg": 22.0,
    "gaze_hysteresis_deg": 5.0,
    "use_iris_refinement": false,
    "calibration": {
      "calibrated": false,
      "base_yaw_deg": 0.0,
      "base_pitch_deg": 0.0,
      "base_roll_deg": 0.0,
      "calibrated_at_utc": null
    }
  },
  "gestures": {
    "enabled": true,
    "sensitivity": "medium",
    "open_palm_action": "overlay",
    "dwell_time_s": 0.45,
    "cooldown_s": 2.0,
    "allow_dismiss_gesture": false
  },
  "privacy_engine": {
    "weights": {
      "extra_face": 85,
      "absence": 75,
      "gaze_away": 55,
      "palm_gesture": 100
    },
    "warning_threshold": 40,
    "protect_threshold": 65,
    "min_hold_s": 2.0,
    "clear_hold_s": 1.5,
    "auto_restore": true,
    "extended_away_lock_s": 30.0,
    "extended_away_lock_enabled": false
  },
  "protection": {
    "actions": {
      "warning": "notify",
      "extra_face": "overlay",
      "absence": "dim",
      "gaze_away": "dim",
      "palm_gesture": "overlay"
    },
    "dim_opacity": 0.78,
    "dim_click_through_on_warning": true,
    "overlay_style": "frosted_shield",
    "overlay_show_reason": true,
    "overlay_exclude_from_capture": false,
    "app_policy_mode": "always",
    "strict_apps": [
      "keepassxc.exe",
      "1password.exe",
      "bitwarden.exe",
      "powershell.exe",
      "windowsterminal.exe"
    ],
    "excluded_apps": [
      "zoom.exe",
      "teams.exe",
      "ms-teams.exe"
    ]
  },
  "hotkeys": {
    "panic_protect": "Ctrl+Alt+Shift+P",
    "instant_lock": "Ctrl+Alt+Shift+L",
    "toggle_pause": "Ctrl+Alt+Shift+S",
    "dismiss_overlay": "Ctrl+Alt+Shift+D"
  }
}
```

### 2.2 Atomic Write & Migration Procedure
1. Validate mutated `AppConfig` fields (bounds, enums, valid hotkey syntax, non-empty required keys).
2. Serialize JSON to `config.json.tmp` in the same directory.
3. Call `f.flush()` + `os.fsync(f.fileno())`.
4. Copy existing valid `config.json` → `config.json.bak`.
5. Execute atomic `os.replace("config.json.tmp", "config.json")`.
6. **Migration Hook:** On load, compare `schema_version` against `CURRENT_SCHEMA_VERSION`. Apply sequential migration functions (`migrate_v1_to_v2`, etc.) before instantiating frozen `AppConfig`. If unrecoverable, back up the broken file as `config.corrupt.<utc>.json`, try `.bak`, else load defaults.

---

## 3. SQLite Database Design (`airsign.db`)

### 3.1 Connection PRAGMAs
Applied on worker connection initialization:
```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 3000;
PRAGMA temp_store = MEMORY;
```

### 3.2 Entity-Relationship Diagram

```mermaid
erDiagram
    SCHEMA_VERSION {
        int version PK
        int applied_at_ms
    }

    MONITOR_SESSIONS {
        int id PK
        int started_at_ms
        int ended_at_ms
        text app_version
        text power_profile
        text camera_label
        int total_threats
        int total_overlays
        int total_locks
        float avg_cpu_pct
        float avg_fps
    }

    PRIVACY_EVENTS {
        int id PK
        int session_id FK
        int ts_utc_ms
        text event_type
        text severity
        text prev_state
        text new_state
        text trigger_reason
        float risk_score
        int duration_ms
        text action_taken
        text app_process
        text summary
        text metadata_json
    }

    DAILY_ROLLUPS {
        text day_utc PK
        int extra_face_count
        int gaze_away_count
        int absence_count
        int palm_trigger_count
        int manual_lock_count
        int overlay_activations
        int protected_duration_ms
    }

    MONITOR_SESSIONS ||--o{ PRIVACY_EVENTS : contains
```

### 3.3 DDL Schema

```sql
CREATE TABLE IF NOT EXISTS schema_version (
    version       INTEGER PRIMARY KEY,
    applied_at_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS monitor_sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at_ms INTEGER NOT NULL,
    ended_at_ms   INTEGER,
    app_version   TEXT    NOT NULL,
    power_profile TEXT    NOT NULL,
    camera_label  TEXT,
    total_threats INTEGER NOT NULL DEFAULT 0,
    total_overlays INTEGER NOT NULL DEFAULT 0,
    total_locks   INTEGER NOT NULL DEFAULT 0,
    avg_cpu_pct   REAL,
    avg_fps       REAL
);

CREATE TABLE IF NOT EXISTS privacy_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     INTEGER REFERENCES monitor_sessions(id) ON DELETE SET NULL,
    ts_utc_ms      INTEGER NOT NULL,
    event_type     TEXT    NOT NULL,   -- e.g. THREAT_DETECTED, PROTECTION_TRIGGERED, STATE_CHANGED, GESTURE_TRIGGERED, CAMERA_ERROR, HOTKEY_USED
    severity       TEXT    NOT NULL,   -- INFO | WARNING | CRITICAL | ERROR
    prev_state     TEXT,
    new_state      TEXT,
    trigger_reason TEXT,               -- EXTRA_FACE | USER_AWAY | GAZE_AWAY | PALM_GESTURE | MANUAL_HOTKEY | CAMERA_LOST | APP_EXCLUDED | ...
    risk_score     REAL    CHECK (risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 100)),
    duration_ms    INTEGER,
    action_taken   TEXT,               -- NONE | NOTIFY | DIM | OVERLAY | LOCK_OS
    app_process    TEXT,               -- basename only, e.g. 'code.exe' (nullable)
    summary        TEXT    NOT NULL,
    metadata_json  TEXT                -- structured small JSON (no images, no raw landmarks, no titles)
);

CREATE TABLE IF NOT EXISTS daily_rollups (
    day_utc               TEXT    PRIMARY KEY,  -- YYYY-MM-DD
    extra_face_count      INTEGER NOT NULL DEFAULT 0,
    gaze_away_count       INTEGER NOT NULL DEFAULT 0,
    absence_count         INTEGER NOT NULL DEFAULT 0,
    palm_trigger_count    INTEGER NOT NULL DEFAULT 0,
    manual_lock_count     INTEGER NOT NULL DEFAULT 0,
    overlay_activations   INTEGER NOT NULL DEFAULT 0,
    protected_duration_ms INTEGER NOT NULL DEFAULT 0
);

-- Indexes for fast Activity History filtering & Dashboard stats
CREATE INDEX IF NOT EXISTS idx_events_ts_desc
    ON privacy_events (ts_utc_ms DESC);

CREATE INDEX IF NOT EXISTS idx_events_type_ts
    ON privacy_events (event_type, ts_utc_ms DESC);

CREATE INDEX IF NOT EXISTS idx_events_severity_ts
    ON privacy_events (severity, ts_utc_ms DESC);

CREATE INDEX IF NOT EXISTS idx_events_reason_ts
    ON privacy_events (trigger_reason, ts_utc_ms DESC);

CREATE INDEX IF NOT EXISTS idx_sessions_started
    ON monitor_sessions (started_at_ms DESC);
```

---

## 4. Event Types & Allowed Metadata Keys

| `event_type` | Severity | Allowed `metadata_json` Keys |
| --- | --- | --- |
| `SESSION_STARTED` / `SESSION_ENDED` | `INFO` | `power_profile`, `camera_fps` |
| `STATE_CHANGED` | `INFO` / `WARNING` | `manual_latch`, `auto_restore` |
| `THREAT_DETECTED` | `WARNING` / `CRITICAL` | `extra_face_count`, `gaze_dir`, `away_s`, `yaw_deg`, `pitch_deg` |
| `PROTECTION_TRIGGERED` | `CRITICAL` | `dim_opacity`, `monitors_count`, `lock_result` |
| `PROTECTION_CLEARED` | `INFO` | `cleared_by` (`auto_safe`, `manual_dismiss`, `session_unlock`) |
| `GESTURE_TRIGGERED` | `INFO` | `gesture`, `confidence`, `dwell_ms` |
| `HOTKEY_USED` | `INFO` | `action_id` |
| `CAMERA_STATUS` | `INFO` / `WARNING` / `ERROR` | `camera_state`, `error_code`, `luminance` |
| `CONFIG_CHANGED` | `INFO` | `changed_sections[]` (never dumps full config repeatedly) |

---

## 5. Retention, Pruning & Export

- **Automatic Retention:** On startup and once every 24 hours, delete `privacy_events` older than `general.retention_days` (default `30`; selectable `7 / 30 / 90 / 365 / Never`). Run `PRAGMA optimize` after large deletes; run `VACUUM` only on explicit user action or when freelist > 30%.
- **Row Cap Guardrail:** Hard cap of `100,000` rows in `privacy_events` (FIFO trim oldest `INFO` rows first) to prevent unbounded disk growth.
- **Database Size Estimate:** ~300 bytes/row → 10,000 rows ≈ 3.0 MB (including indexes).
- **Read-Only UI Queries:** Activity History uses parameterized SQL with `LIMIT 100 OFFSET ?` pagination and a short-lived read-only connection (`mode=ro`) OR async query request to `AirSign-Storage` so UI never stalls waiting on writes.
- **Export:** Users can export filtered event metadata to **CSV** (with formula-injection neutralization: prefix cells starting with `=`, `+`, `-`, `@` with `'`) or **JSON**.
- **Clear History:** Executes `DELETE FROM privacy_events; DELETE FROM daily_rollups; DELETE FROM monitor_sessions WHERE ended_at_ms IS NOT NULL;` inside a single transaction after user confirmation.
