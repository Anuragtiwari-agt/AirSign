"""Dedicated background webcam capture worker with disconnect detection & recovery."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

import cv2

from airsign.core.clock import Clock, SystemClock
from airsign.core.config import CameraConfig
from airsign.core.enums import CameraState, FrameQuality
from airsign.core.events import CameraStatusEvent
from airsign.core.interfaces import CameraSource
from airsign.vision.camera_source import OpenCVCameraSource
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.frame_slot import LatestFrameSlot, PreviewFrameSlot

logger = logging.getLogger("airsign.vision.capture_worker")


class CaptureWorker:
    """Runs camera acquisition independently from UI & inference on 'AirSign-Capture'."""

    def __init__(
        self,
        config: CameraConfig,
        inference_slot: LatestFrameSlot,
        preview_slot: PreviewFrameSlot | None = None,
        *,
        source: CameraSource | None = None,
        clock: Clock | None = None,
        on_status: Callable[[CameraStatusEvent], None] | None = None,
    ) -> None:
        self._cfg = config
        self._inference_slot = inference_slot
        self._preview_slot = preview_slot
        self._source: CameraSource = source if source is not None else OpenCVCameraSource()
        self._clock: Clock = clock if clock is not None else SystemClock()
        self._on_status = on_status

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._reopen_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._cfg_lock = threading.Lock()
        self._seq: int = 0
        self._state: CameraState = CameraState.DISCONNECTED
        self._last_status: CameraStatusEvent | None = None

    @property
    def state(self) -> CameraState:
        return self._state

    @property
    def last_status(self) -> CameraStatusEvent | None:
        return self._last_status

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._pause_event.clear()
        self._thread = threading.Thread(target=self._run, name="AirSign-Capture", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.5) -> None:
        self._stop_event.set()
        self._pause_event.clear()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None
        self._source.release()
        self._emit_status(CameraState.DISCONNECTED, 0.0, 0, 0, 0.0, FrameQuality.OK)

    def pause(self) -> None:
        self._pause_event.set()

    def resume(self) -> None:
        self._pause_event.clear()

    def reconfigure(self, config: CameraConfig) -> None:
        with self._cfg_lock:
            needs_reopen = (
                config.device_index != self._cfg.device_index
                or config.width != self._cfg.width
                or config.height != self._cfg.height
                or config.target_fps != self._cfg.target_fps
            )
            self._cfg = config
        if needs_reopen:
            self._reopen_event.set()

    def _get_cfg(self) -> CameraConfig:
        with self._cfg_lock:
            return self._cfg

    def _emit_status(
        self,
        state: CameraState,
        fps: float,
        width: int,
        height: int,
        luminance: float,
        quality: FrameQuality,
        error_message: str | None = None,
    ) -> None:
        self._state = state
        cfg = self._get_cfg()
        evt = CameraStatusEvent(
            state=state,
            device_index=cfg.device_index,
            device_name=cfg.device_name or f"Camera {cfg.device_index}",
            actual_fps=round(fps, 1),
            width=width,
            height=height,
            mean_luminance=round(luminance, 1),
            quality=quality,
            error_message=error_message,
            ts_mono=self._clock.monotonic(),
        )
        self._last_status = evt
        if self._on_status is not None:
            try:
                self._on_status(evt)
            except Exception as exc:
                logger.debug("Status callback error: %s", exc)

    def _sleep_interruptible(self, seconds: float) -> None:
        deadline = time.monotonic() + max(0.0, seconds)
        while not self._stop_event.is_set() and not self._reopen_event.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            self._stop_event.wait(timeout=min(0.1, remaining))

    def _run(self) -> None:
        backoff = self._get_cfg().reconnect_initial_s
        consecutive_failures = 0
        fps_window_start = time.monotonic()
        fps_count = 0
        actual_fps = 0.0
        last_status_ts = 0.0

        while not self._stop_event.is_set():
            cfg = self._get_cfg()

            if self._pause_event.is_set():
                if self._source.is_opened():
                    self._source.release()
                if self._state != CameraState.PAUSED:
                    self._emit_status(CameraState.PAUSED, 0.0, 0, 0, 0.0, FrameQuality.OK)
                self._stop_event.wait(timeout=0.1)
                continue

            if self._reopen_event.is_set():
                self._reopen_event.clear()
                self._source.release()
                backoff = cfg.reconnect_initial_s
                consecutive_failures = 0

            if not self._source.is_opened():
                target_state = CameraState.RECONNECTING if consecutive_failures > 0 else CameraState.CONNECTING
                self._emit_status(target_state, 0.0, 0, 0, 0.0, FrameQuality.OK)
                ok = self._source.open(cfg.device_index, cfg.width, cfg.height, cfg.target_fps)
                if not ok:
                    consecutive_failures += 1
                    self._emit_status(
                        CameraState.RECONNECTING,
                        0.0,
                        0,
                        0,
                        0.0,
                        FrameQuality.OK,
                        error_message=f"Camera {cfg.device_index} unavailable; retrying in {backoff:.1f}s",
                    )
                    self._sleep_interruptible(backoff)
                    backoff = min(cfg.reconnect_max_s, backoff * 2.0)
                    continue
                backoff = cfg.reconnect_initial_s
                consecutive_failures = 0
                fps_window_start = time.monotonic()
                fps_count = 0

            tick_start = time.monotonic()
            ok, frame = self._source.read()
            if not ok or frame is None:
                consecutive_failures += 1
                if consecutive_failures >= cfg.consecutive_failures_to_reconnect:
                    logger.warning("Camera %d disconnected (%d read failures); recovering", cfg.device_index, consecutive_failures)
                    self._source.release()
                    self._emit_status(
                        CameraState.RECONNECTING,
                        0.0,
                        0,
                        0,
                        0.0,
                        FrameQuality.OK,
                        error_message="Camera disconnected — attempting recovery",
                    )
                    self._sleep_interruptible(backoff)
                    backoff = min(cfg.reconnect_max_s, backoff * 2.0)
                else:
                    time.sleep(0.02)
                continue

            consecutive_failures = 0

            # Optional horizontal mirror once at capture boundary so preview & pose stay intuitive
            if cfg.mirror_preview:
                frame = cv2.flip(frame, 1)

            ts_mono = self._clock.monotonic()
            self._seq += 1
            self._inference_slot.publish(self._seq, ts_mono, frame)
            if self._preview_slot is not None:
                self._preview_slot.publish_if_enabled(self._seq, ts_mono, frame)

            fps_count += 1
            now = time.monotonic()
            elapsed_fps = now - fps_window_start
            if elapsed_fps >= 1.0:
                actual_fps = fps_count / elapsed_fps
                fps_count = 0
                fps_window_start = now

            if (now - last_status_ts) >= 1.0 or self._state != CameraState.ACTIVE:
                last_status_ts = now
                diag = analyze_frame_quality(frame, cfg)
                self._emit_status(
                    CameraState.ACTIVE,
                    actual_fps,
                    diag.width,
                    diag.height,
                    diag.mean_luminance,
                    diag.quality,
                )

            # Rate-limit capture loop to target_fps
            frame_budget = 1.0 / max(cfg.target_fps, 1)
            spent = time.monotonic() - tick_start
            if spent < frame_budget:
                self._stop_event.wait(timeout=frame_budget - spent)

        self._source.release()
