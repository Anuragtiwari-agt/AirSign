"""Minimal-metadata SQLite WAL activity event repository.

Privacy invariant:
  Stores ONLY abstract event metadata (category, timestamp, threat level,
  protection action, short description). Never stores webcam images, video
  frames, landmark arrays, or raw window titles.
"""

from __future__ import annotations

import csv
import logging
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from airsign.core.paths import get_user_data_dir

logger = logging.getLogger("airsign.storage.sqlite_repo")


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    id: int
    ts_utc_ms: int
    category: str        # SECURITY | SYSTEM | GESTURE | CALIBRATION | CONFIG
    threat_level: str    # INFO | LOW | MEDIUM | HIGH | CRITICAL
    action: str          # NONE | DIM | OVERLAY | LOCK_OS | RECOVER | PAUSE | RESUME | ...
    description: str


def _csv_safe(value: str) -> str:
    """Neutralize Excel CSV formula injection prefixes."""
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class ActivityRepository:
    """Thread-safe SQLite WAL repository for AirSign activity timeline."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._path = db_path if db_path is not None else (get_user_data_dir() / "airsign.db")
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path), check_same_thread=False, timeout=5.0)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    @property
    def db_path(self) -> Path:
        return self._path

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode = WAL;")
            self._conn.execute("PRAGMA synchronous = NORMAL;")
            self._conn.execute("PRAGMA busy_timeout = 3000;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS activity_events (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts_utc_ms    INTEGER NOT NULL,
                    category     TEXT    NOT NULL,
                    threat_level TEXT    NOT NULL,
                    action       TEXT    NOT NULL,
                    description  TEXT    NOT NULL
                );
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_activity_ts ON activity_events (ts_utc_ms DESC);"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_activity_cat ON activity_events (category, ts_utc_ms DESC);"
            )
            self._conn.commit()

    def record(
        self,
        *,
        category: str,
        threat_level: str,
        action: str,
        description: str,
        ts_utc_ms: int | None = None,
    ) -> int:
        ts = int(time.time() * 1000) if ts_utc_ms is None else ts_utc_ms
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO activity_events (ts_utc_ms, category, threat_level, action, description) VALUES (?, ?, ?, ?, ?);",
                (ts, category, threat_level, action, description),
            )
            self._conn.commit()
            return int(cur.lastrowid or 0)

    def query(
        self,
        *,
        category: str | None = None,
        threat_level: str | None = None,
        search: str = "",
        limit: int = 150,
    ) -> list[ActivityEvent]:
        clauses: list[str] = []
        params: list[object] = []

        if category and category != "ALL":
            clauses.append("category = ?")
            params.append(category)
        if threat_level and threat_level != "ALL":
            clauses.append("threat_level = ?")
            params.append(threat_level)
        if search.strip():
            clauses.append("LOWER(description) LIKE ?")
            params.append(f"%{search.strip().lower()}%")

        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT id, ts_utc_ms, category, threat_level, action, description FROM activity_events {where} ORDER BY ts_utc_ms DESC, id DESC LIMIT ?;"
        params.append(max(1, min(2000, limit)))

        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [
            ActivityEvent(
                id=int(r["id"]),
                ts_utc_ms=int(r["ts_utc_ms"]),
                category=str(r["category"]),
                threat_level=str(r["threat_level"]),
                action=str(r["action"]),
                description=str(r["description"]),
            )
            for r in rows
        ]

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM activity_events;").fetchone()
        return int(row[0]) if row else 0

    def prune_older_than_days(self, days: int) -> int:
        if days <= 0:
            return 0
        cutoff_ms = int((time.time() - days * 86400) * 1000)
        with self._lock:
            cur = self._conn.execute("DELETE FROM activity_events WHERE ts_utc_ms < ?;", (cutoff_ms,))
            self._conn.commit()
            return int(cur.rowcount or 0)

    def clear_all(self) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM activity_events;")
            self._conn.commit()
            return int(cur.rowcount or 0)

    def export_csv(self, dest: Path, events: list[ActivityEvent] | None = None) -> int:
        rows = events if events is not None else self.query(limit=2000)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "timestamp_utc_ms", "category", "threat_level", "action", "description"])
            for e in rows:
                writer.writerow([
                    e.id,
                    e.ts_utc_ms,
                    _csv_safe(e.category),
                    _csv_safe(e.threat_level),
                    _csv_safe(e.action),
                    _csv_safe(e.description),
                ])
        return len(rows)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
