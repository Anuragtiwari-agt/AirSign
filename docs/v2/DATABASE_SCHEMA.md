# AirSign 2.0 — Database & Configuration Schema

**Document ID:** AS2-DB-001  
**Version:** 2.0.0-draft  
**Storage Root:** `%LOCALAPPDATA%\AirSign\` (100% local, zero cloud sync)

---

## 1. Hybrid Local Storage Strategy

| File | Engine | Contents | Zero-Media Rule |
| --- | --- | --- | --- |
| `config.json` (+ `.bak`) | Atomic UTF-8 JSON (`schema_version: 2`) | Modes, profiles, thresholds, gestures, hotkeys, App Guard rules, schedules, calibration baseline, UI prefs | Never stores images/embeddings |
| `airsign.db` (+ `-wal`, `-shm`) | SQLite 3 (WAL mode) | Sessions, privacy/security event timeline, face entry/exit durations, daily stats rollups, periodic perf metrics | Never stores frames, landmarks, or raw window titles |
| `reid.bin` *(optional P2)* | Windows DPAPI blob | Created **only** if user explicitly opts into local face re-ID; deleted on opt-out | Single encrypted vector only |
| `logs/airsign.log` | Rotating text (`5 × 2 MB`) | Technical diagnostics with `<USER_HOME>` redaction | Zero PII/frames |

---

## 2. SQLite `v2` Entity-Relationship Diagram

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
        text active_mode
        text power_profile
        int duration_s
        int activations
        float avg_cpu_pct
        float avg_rss_mb
        float avg_inf_ms
    }
    ACTIVITY_EVENTS {
        int id PK
        int session_id FK
        int ts_utc_ms
        text category
        text threat_level
        text action
        text reason
        float risk_score
        float confidence
        text app_process
        text description
    }
    FACE_VISITS {
        int id PK
        int session_id FK
        int track_id
        int is_primary
        int entered_at_ms
        int exited_at_ms
        int duration_ms
        float peak_confidence
    }
    DAILY_ROLLUPS {
        text day_utc PK
        int monitoring_seconds
        int overlay_activations
        int dim_activations
        int lock_activations
        int extra_face_events
        int gaze_away_events
        int absence_events
        int gesture_triggers
        float avg_confidence
    }
    PERF_SAMPLES {
        int id PK
        int ts_utc_ms
        float cpu_pct
        float rss_mb
        float fps
        float inf_p50_ms
        float inf_p95_ms
    }

    MONITOR_SESSIONS ||--o{ ACTIVITY_EVENTS : logs
    MONITOR_SESSIONS ||--o{ FACE_VISITS : tracks
```

---

## 3. DDL (`schema_version = 2`)

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 3000;

CREATE TABLE IF NOT EXISTS schema_version (
    version       INTEGER PRIMARY KEY,
    applied_at_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS monitor_sessions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at_ms  INTEGER NOT NULL,
    ended_at_ms    INTEGER,
    app_version    TEXT    NOT NULL,
    active_mode    TEXT    NOT NULL,
    power_profile  TEXT    NOT NULL,
    duration_s     INTEGER NOT NULL DEFAULT 0,
    activations    INTEGER NOT NULL DEFAULT 0,
    avg_cpu_pct    REAL,
    avg_rss_mb     REAL,
    avg_inf_ms     REAL
);

-- Backward-compatible evolution of v1.0.0 activity_events
CREATE TABLE IF NOT EXISTS activity_events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   INTEGER REFERENCES monitor_sessions(id) ON DELETE SET NULL,
    ts_utc_ms    INTEGER NOT NULL,
    category     TEXT    NOT NULL,   -- SECURITY | GESTURE | CALIBRATION | AUTOMATION | SYSTEM | CONFIG
    threat_level TEXT    NOT NULL,   -- INFO | ADVISORY | LOW | MEDIUM | HIGH | CRITICAL
    action       TEXT    NOT NULL,
    reason       TEXT,
    risk_score   REAL    CHECK (risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 100)),
    confidence   REAL    CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    app_process  TEXT,               -- basename only, e.g. 'code.exe'
    description  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS face_visits (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER REFERENCES monitor_sessions(id) ON DELETE SET NULL,
    track_id        INTEGER NOT NULL,
    is_primary      INTEGER NOT NULL CHECK (is_primary IN (0, 1)),
    entered_at_ms   INTEGER NOT NULL,
    exited_at_ms    INTEGER,
    duration_ms     INTEGER,
    peak_confidence REAL
);

CREATE TABLE IF NOT EXISTS daily_rollups (
    day_utc             TEXT    PRIMARY KEY,   -- YYYY-MM-DD
    monitoring_seconds  INTEGER NOT NULL DEFAULT 0,
    overlay_activations INTEGER NOT NULL DEFAULT 0,
    dim_activations     INTEGER NOT NULL DEFAULT 0,
    lock_activations    INTEGER NOT NULL DEFAULT 0,
    extra_face_events   INTEGER NOT NULL DEFAULT 0,
    gaze_away_events    INTEGER NOT NULL DEFAULT 0,
    absence_events      INTEGER NOT NULL DEFAULT 0,
    gesture_triggers    INTEGER NOT NULL DEFAULT 0,
    avg_confidence      REAL
);

CREATE TABLE IF NOT EXISTS perf_samples (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc_ms  INTEGER NOT NULL,
    cpu_pct    REAL    NOT NULL,
    rss_mb     REAL    NOT NULL,
    fps        REAL    NOT NULL,
    inf_p50_ms REAL    NOT NULL,
    inf_p95_ms REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_act_ts     ON activity_events (ts_utc_ms DESC);
CREATE INDEX IF NOT EXISTS idx_act_cat    ON activity_events (category, ts_utc_ms DESC);
CREATE INDEX IF NOT EXISTS idx_act_lvl    ON activity_events (threat_level, ts_utc_ms DESC);
CREATE INDEX IF NOT EXISTS idx_visits_ts  ON face_visits (entered_at_ms DESC);
CREATE INDEX IF NOT EXISTS idx_perf_ts    ON perf_samples (ts_utc_ms DESC);
```

---

## 4. Migration from `v1.0.0` (`v1 → v2`)
1. Detect `activity_events` exists without `session_id` / `schema_version`.
2. Backup `airsign.db` → `airsign.v1.bak.db`.
3. Execute `ALTER TABLE activity_events ADD COLUMN ...` for each new nullable column (`session_id`, `reason`, `risk_score`, `confidence`, `app_process`).
4. Create `monitor_sessions`, `face_visits`, `daily_rollups`, `perf_samples`, and `schema_version` (`version = 2`).
5. Preserve 100% of existing `v1.0.0` event rows seamlessly.

---

## 5. `config.json` v2 Top-Level Structure
Adds `profiles` (5 built-in presets + user `custom_profiles[]`), `automation` (`idle_timeout_s`, `idle_action`, `schedules[]`, `external_display_mode`), `gestures` (map for all 5 gestures), `quick_shield` (`enabled`, `x`, `y`, `opacity`), and `privacy_center` (`reid_opt_in: false`, `reid_consented_at_utc: null`). Atomic write (`tmp` + `fsync` + `.bak` + `os.replace`) and strict bounds clamping (`BUG-006` invariant) apply to **all** numeric keys.

---

## 6. Retention & Export Rules
- `activity_events` & `face_visits`: pruned by `retention_days` (default `30`; `7/30/90/365/0`), hard cap `100,000` rows.
- `perf_samples`: rolling `7 days` (`1 sample / 30 s` persisted ≈ `20k` rows max ≈ `1.2 MB`).
- CSV export neutralizes formula-injection prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`).
