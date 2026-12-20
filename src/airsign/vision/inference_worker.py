"""Dedicated CPU inference thread pulling latest frames with frame skipping."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from airsign.core.clock import Clock, SystemClock
from airsign.core.config import CameraConfig
from airsign.core.events import VisionObservation
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.frame_slot import LatestFrameSlot

logger = logging.getLogger("airsign.vision.inference_worker")


class InferenceWorker:
    """Consumes LatestFrameSlot on 'AirSign-Inference', skipping stale intermediate frames."""

    def __init__(
        self,
        frame_slot: LatestFrameSlot,
        pipeline: Any,  # VisionPipeline or compatible test double
        camera_config: CameraConfig,
        *,
        clock: Clock | None = None,
        on_observation: Callable[[VisionObservation], None] | None = None,
    ) -> None:
        self._frame_slot = frame_slot
        self._pipeline = pipeline
        self._cam_cfg = camera_config
        self._clock: Clock = clock if clock is not None else SystemClock()
        self._on_observation = on_observation

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_obs_lock = threading.Lock()
        self._last_obs: VisionObservation | None = None
        self._last_seq: int = 0
        self._skipped_total: int = 0

    @property
    def last_observation(self) -> VisionObservation | None:
        with self._last_obs_lock:
            return self._last_obs

    def update_camera_config(self, cfg: CameraConfig) -> None:
        self._cam_cfg = cfg

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="AirSign-Inference", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.5) -> None:
        self._stop_event.set()
        self._frame_slot.wake()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _run(self) -> None:
        fps_start = time.monotonic()
        fps_count = 0
        eff_fps = 0.0

        while not self._stop_event.is_set():
            pkt = self._frame_slot.get_latest(self._last_seq, timeout=0.15)
            if pkt is None:
                continue

            gap = pkt.seq - self._last_seq - 1
            if self._last_seq > 0 and gap > 0:
                self._skipped_total += gap
            self._last_seq = pkt.seq

            try:
                diag = analyze_frame_quality(pkt.frame, self._cam_cfg)
                obs = self._pipeline.process_frame(
                    seq=pkt.seq,
                    ts_mono=pkt.ts_mono,
                    frame_bgr=pkt.frame,
                    diagnostics=diag,
                    skipped_frames=self._skipped_total,
                    effective_fps=eff_fps,
                )
            except Exception as exc:
                logger.exception("Inference error on frame seq=%d: %s", pkt.seq, exc)
                continue

            fps_count += 1
            now = time.monotonic()
            if (now - fps_start) >= 1.0:
                eff_fps = fps_count / (now - fps_start)
                fps_count = 0
                fps_start = now

            with self._last_obs_lock:
                self._last_obs = obs

            if self._on_observation is not None:
                try:
                    self._on_observation(obs)
                except Exception as exc:
                    logger.debug("Observation callback error: %s", exc)
