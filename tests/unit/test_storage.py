"""Unit tests for unified ConfigStore and minimal-metadata SQLite ActivityRepository."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from airsign.core.enums import AppPolicyMode, OverlayStyle
from airsign.storage.config_store import AppConfig, ConfigStore
from airsign.storage.sqlite_repo import ActivityRepository


def test_config_store_roundtrip_and_backup_recovery(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    store = ConfigStore(cfg_path)

    cfg = AppConfig(
        overlay=replace(AppConfig().overlay, style=OverlayStyle.OPAQUE_BLACK),
        window_policy=replace(AppConfig().window_policy, mode=AppPolicyMode.ONLY_PROTECTED_APPS, protected_apps=("code.exe",)),
        general=replace(AppConfig().general, retention_days=90),
    )
    store.save(cfg)
    assert store.load().overlay.style == OverlayStyle.OPAQUE_BLACK
    assert store.load().window_policy.mode == AppPolicyMode.ONLY_PROTECTED_APPS
    assert store.load().general.retention_days == 90

    # Second save creates .bak; corrupting primary recovers from .bak!
    store.save(replace(cfg, general=replace(cfg.general, retention_days=14)))
    cfg_path.write_text("{corrupt json", encoding="utf-8")
    recovered = store.load()
    assert recovered.general.retention_days == 90


def test_activity_repo_query_filter_and_csv_escape(tmp_path: Path) -> None:
    repo = ActivityRepository(tmp_path / "airsign.db")
    try:
        repo.record(category="SECURITY", threat_level="HIGH", action="OVERLAY", description="Extra face detected", ts_utc_ms=1000)
        repo.record(category="GESTURE", threat_level="MEDIUM", action="PALM_TRIGGER", description="=SUM(A1:A2) palm", ts_utc_ms=2000)
        repo.record(category="SYSTEM", threat_level="INFO", action="START", description="Started cleanly", ts_utc_ms=3000)

        assert repo.count() == 3
        sec = repo.query(category="SECURITY")
        assert len(sec) == 1 and sec[0].action == "OVERLAY"

        hits = repo.query(search="palm")
        assert len(hits) == 1

        csv_out = tmp_path / "events.csv"
        exported = repo.export_csv(csv_out)
        assert exported == 3
        content = csv_out.read_text(encoding="utf-8")
        # Excel formula injection must be neutralized!
        assert "'=SUM(A1:A2) palm" in content

        repo.clear_all()
        assert repo.count() == 0
    finally:
        repo.close()
