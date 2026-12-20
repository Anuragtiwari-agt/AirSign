"""Integration tests: bounded frame slots, reconnect recovery, shutdown, and offline MediaPipe smoke."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import numpy as np
import pytest

from airsign.core.config import CameraConfig, VisionConfig
from airsign.core.enums import CameraState
from airsign.core.paths import get_models_dir
from airsign.vision.capture_worker import CaptureWorker
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.frame_slot import LatestFrameSlot, PreviewFrameSlot
from airsign.vision.model_loader import (
    MODEL_FACE_DETECTOR,
    MODEL_FACE_LANDMARKER,
    MODEL_HAND_LANDMARKER,
    list_model_status,
)
from airsign.vision.pipeline import VisionPipeline
from conftest import FakeCameraSource


def test_latest_frame_slot_drops_stale_and_preview_gating(sample_bgr: np.ndarray) -> None:
    slot = LatestFrameSlot()
    for seq in range(1, 11):
        slot.publish(seq, seq * 0.01, sample_bgr)
    pkt = slot.get_latest(last_seq=0, timeout=0.1)
    assert pkt is not None
    assert pkt.seq == 10
    assert slot.stats == (10, 9)

    preview = PreviewFrameSlot(initially_enabled=False)
    assert preview.publish_if_enabled(1, 0.1, sample_bgr) is False
    assert preview.peek() is None
    preview.set_enabled(True)
    assert preview.publish_if_enabled(2, 0.2, sample_bgr) is True
    assert preview.peek() is not None
    preview.set_enabled(False)
    assert preview.peek() is None


def test_capture_worker_recovers_after_disconnect_and_stops_cleanly() -> None:
    src = FakeCameraSource(fail_open_count=1, fail_read_after=3)
    cfg = CameraConfig(
        target_fps=30,
        reconnect_initial_s=0.05,
        reconnect_max_s=0.1,
        consecutive_failures_to_reconnect=2,
    )
    slot = LatestFrameSlot()
    states: list[CameraState] = []
    worker = CaptureWorker(cfg, slot, source=src, on_status=lambda e: states.append(e.state))
    worker.start()
    time.sleep(0.55)
    worker.stop(timeout=2.0)

    assert CameraState.RECONNECTING in states
    assert CameraState.ACTIVE in states
    assert src.open_calls >= 2
    assert src.is_opened() is False


@pytest.mark.mediapipe
def test_mediapipe_cpu_pipeline_loads_from_unicode_space_path(tmp_path: Path) -> None:
    """Verify real offline CPU MediaPipe models load via buffer even from path with spaces & Unicode."""
    statuses = list_model_status()
    if any(s != "VERIFIED" for s in statuses.values()):
        pytest.skip(f"Offline models not ready: {statuses}")

    weird_dir = tmp_path / "AirSign Café Models"
    weird_dir.mkdir(parents=True)
    src_dir = get_models_dir()
    for fname in (MODEL_FACE_DETECTOR, MODEL_FACE_LANDMARKER, MODEL_HAND_LANDMARKER, "checksums.json"):
        shutil.copy2(src_dir / fname, weird_dir / fname)

    cfg = VisionConfig()
    pipe = VisionPipeline(cfg, models_dir=weird_dir, verify_checksums=True)
    try:
        frame = np.full((480, 640, 3), 120, dtype=np.uint8)
        diag = analyze_frame_quality(frame, cfg.camera)
        obs = pipe.process_frame(seq=1, ts_mono=1.0, frame_bgr=frame, diagnostics=diag, force_all=True)
        assert obs.face_ran is True
        assert obs.landmarker_ran is True
        assert obs.hands_ran is True
        assert obs.inference_ms >= 0.0
    finally:
        pipe.close()
