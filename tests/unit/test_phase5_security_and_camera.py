"""Phase 5 Security, Tampering, Bounds & Camera Release Regression Tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from airsign.core.config import VisionConfig
from airsign.core.errors import ModelIntegrityError
from airsign.core.paths import get_models_dir
from airsign.storage.config_store import ConfigStore
from airsign.storage.sqlite_repo import ActivityRepository
from airsign.vision.model_loader import (
    MODEL_FACE_DETECTOR,
    MODEL_FACE_LANDMARKER,
    MODEL_HAND_LANDMARKER,
    load_model_buffer,
)


def test_tampered_config_values_safely_clamped(tmp_path: Path) -> None:
    """BUG-006 regression: out-of-range tampered config values cannot break protection."""
    cfg_path = tmp_path / "config.json"
    tampered = {
        "schema_version": 1,
        "privacy": {
            "suspicious_threshold": -500,
            "protect_threshold": 9999,
            "recovery_hold_s": -5,
            "auto_lock_after_s": 0.01,
        },
        "dim": {
            "active_opacity": 99.0,
            "suspicious_opacity": -2.0,
        },
        "general": {
            "retention_days": -30,
        },
    }
    cfg_path.write_text(json.dumps(tampered), encoding="utf-8")
    loaded = ConfigStore(cfg_path).load()

    assert 5.0 <= loaded.privacy.suspicious_threshold <= 95.0
    assert 10.0 <= loaded.privacy.protect_threshold <= 100.0
    assert 0.1 <= loaded.privacy.recovery_hold_s <= 30.0
    assert 5.0 <= loaded.privacy.auto_lock_after_s <= 600.0
    assert loaded.dim.active_opacity == 0.95
    assert loaded.dim.suspicious_opacity == 0.15
    assert loaded.general.retention_days == 0


def test_tampered_model_rejected_by_sha256(tmp_path: Path) -> None:
    src_dir = get_models_dir()
    if not (src_dir / MODEL_FACE_DETECTOR).exists():
        pytest.skip("Models not downloaded")

    dst_dir = tmp_path / "models"
    dst_dir.mkdir()
    shutil.copy2(src_dir / "checksums.json", dst_dir / "checksums.json")
    for name in (MODEL_FACE_DETECTOR, MODEL_FACE_LANDMARKER, MODEL_HAND_LANDMARKER):
        shutil.copy2(src_dir / name, dst_dir / name)

    # Corrupt 1 byte inside model file
    target = dst_dir / MODEL_FACE_DETECTOR
    data = bytearray(target.read_bytes())
    data[1200] ^= 0xFF
    target.write_bytes(bytes(data))

    with pytest.raises(ModelIntegrityError):
        load_model_buffer(MODEL_FACE_DETECTOR, models_dir=dst_dir, verify_checksum=True)


def test_sql_injection_search_safety(tmp_path: Path) -> None:
    repo = ActivityRepository(tmp_path / "sec.db")
    try:
        repo.record(category="SECURITY", threat_level="INFO", action="ARM", description="Normal event")
        # Classic SQLi payload must return 0 rows and NEVER drop the table
        res = repo.query(search="' OR '1'='1'; DROP TABLE activity_events; --")
        assert res == []
        assert repo.count() == 1
    finally:
        repo.close()


def test_config_rejects_corrupt_json_gracefully_with_defaults(tmp_path: Path) -> None:
    cfg_path = tmp_path / "bad.json"
    cfg_path.write_text("{{{not json at all", encoding="utf-8")
    loaded = ConfigStore(cfg_path).load()
    assert loaded.schema_version == 1
    assert loaded.privacy.allow_auto_os_lock is False  # safe default preserved


def test_vision_config_no_image_fields_serialized() -> None:
    serialized = json.dumps(VisionConfig().to_dict()).lower()
    for forbidden in ("image_bytes", "frame_data", "embedding", "face_vector", "screenshot"):
        assert forbidden not in serialized
