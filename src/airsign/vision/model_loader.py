"""Offline MediaPipe .task model loader with SHA-256 verification.

Loads raw bytes into memory for BaseOptions(model_asset_buffer=...) to avoid
known Windows MediaPipe C++ file-loader issues with spaces or Unicode paths.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from airsign.core.errors import ModelIntegrityError, ModelLoadError
from airsign.core.paths import get_models_dir

logger = logging.getLogger("airsign.vision.model_loader")

MODEL_FACE_DETECTOR = "blaze_face_short_range.tflite"
MODEL_FACE_LANDMARKER = "face_landmarker.task"
MODEL_HAND_LANDMARKER = "hand_landmarker.task"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_checksum_manifest(models_dir: Path | None = None) -> dict[str, dict[str, object]]:
    target = (models_dir or get_models_dir()) / "checksums.json"
    if not target.exists():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception as exc:
        logger.warning("Failed to parse model checksum manifest: %s", exc)
        return {}


def load_model_buffer(
    filename: str,
    *,
    models_dir: Path | None = None,
    verify_checksum: bool = True,
) -> bytes:
    """Read and optionally SHA-256 verify a local MediaPipe .task model bundle."""
    base_dir = models_dir if models_dir is not None else get_models_dir()
    model_path = base_dir / filename
    if not model_path.exists():
        raise ModelLoadError(
            f"Missing offline model '{filename}' at {model_path}. "
            "Run 'python scripts/download_models.py' once while online."
        )

    data = model_path.read_bytes()
    if len(data) < 1024:
        raise ModelLoadError(f"Model file '{filename}' appears truncated ({len(data)} bytes).")

    if verify_checksum:
        manifest = load_checksum_manifest(base_dir)
        entry = manifest.get(filename)
        if entry and isinstance(entry.get("sha256"), str):
            expected = str(entry["sha256"]).lower()
            actual = compute_sha256(data).lower()
            if actual != expected:
                raise ModelIntegrityError(
                    f"SHA-256 mismatch for '{filename}': expected {expected[:12]}..., got {actual[:12]}..."
                )
            logger.debug("Verified SHA-256 for %s (%d bytes)", filename, len(data))
        else:
            logger.warning("No checksum entry found for '%s'; skipping hash check", filename)

    return data


def list_model_status(models_dir: Path | None = None) -> dict[str, str]:
    """Return verification status for each required offline model."""
    base_dir = models_dir if models_dir is not None else get_models_dir()
    manifest = load_checksum_manifest(base_dir)
    statuses: dict[str, str] = {}
    for name in (MODEL_FACE_DETECTOR, MODEL_FACE_LANDMARKER, MODEL_HAND_LANDMARKER):
        path = base_dir / name
        if not path.exists():
            statuses[name] = "MISSING"
            continue
        entry = manifest.get(name)
        if not entry or not isinstance(entry.get("sha256"), str):
            statuses[name] = "UNVERIFIED"
            continue
        actual = compute_sha256(path.read_bytes()).lower()
        statuses[name] = "VERIFIED" if actual == str(entry["sha256"]).lower() else "CORRUPT"
    return statuses
