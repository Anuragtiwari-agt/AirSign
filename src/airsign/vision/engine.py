"""High-level Phase 2 VisionEngine facade wiring capture, inference, tracking, gaze, gesture, and calibration."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from airsign.core.clock import Clock, SystemClock
from airsign.core.config import VisionConfig
from airsign.core.enums import CalibrationStatus
from airsign.core.events import (
    CalibrationProfile,
    CalibrationProgress,
    CameraStatusEvent,
    VisionFrameAnalysis,
    VisionObservation,
)
from airsign.core.interfaces import CameraSource
from airsign.privacy.calibration import CalibrationWorkflow
from airsign.privacy.face_tracker import FaceTracker
from airsign.privacy.gaze_analyzer import GazeAnalyzer
from airsign.privacy.gesture_analyzer import GestureAnalyzer
from airsign.vision.capture_worker import CaptureWorker
from airsign.vision.frame_slot import FramePacket, LatestFrameSlot, PreviewFrameSlot
from airsign.vision.inference_worker import InferenceWorker
from airsign.vision.pipeline import VisionPipeline

logger = logging.getLogger("airsign.vision.engine")


class VisionEngine:
    """Thread-safe coordinator for AirSign's complete Phase 2 computer vision subsystem."""

    def __init__(
        self,
        config: VisionConfig | None = None,
        *,
        models_dir: Path | None = None,
        verify_checksums: bool = True,
        camera_source: CameraSource | None = None,
        clock: Clock | None = None,
        enable_preview: bool = False,
        enable_face: bool = True,
        enable_landmarker: bool = True,
        enable_hands: bool = True,
    ) -> None:
        self._cfg = (config or VisionConfig()).validate()
        self._clock: Clock = clock if clock is not None else SystemClock()
        self._models_dir = models_dir
        self._verify_checksums = verify_checksums
        self._enable_face = enable_face
        self._enable_landmarker = enable_landmarker
        self._enable_hands = enable_hands

        self._lock = threading.Lock()
        self._latest_slot = LatestFrameSlot()
        self._preview_slot = PreviewFrameSlot(initially_enabled=enable_preview)

        self._face_tracker = FaceTracker(self._cfg.face, self._cfg.calibration)
        self._gaze_analyzer = GazeAnalyzer(self._cfg.gaze, self._cfg.calibration)
        self._gesture_analyzer = GestureAnalyzer(self._cfg.gesture)
        self._calibrator = CalibrationWorkflow(self._cfg.calibration_cfg)

        self._latest_analysis: VisionFrameAnalysis | None = None
        self._latest_cal_progress: CalibrationProgress | None = None
        self._latest_cam_status: CameraStatusEvent | None = None

        self._pipeline: VisionPipeline | None = None
        self._capture = CaptureWorker(
            self._cfg.camera,
            self._latest_slot,
            self._preview_slot,
            source=camera_source,
            clock=self._clock,
            on_status=self._handle_cam_status,
        )
        self._inference: InferenceWorker | None = None

    @property
    def config(self) -> VisionConfig:
        return self._cfg

    @property
    def preview_slot(self) -> PreviewFrameSlot:
        return self._preview_slot

    def start(self) -> None:
        if self._pipeline is None:
            self._pipeline = VisionPipeline(
                self._cfg,
                models_dir=self._models_dir,
                verify_checksums=self._verify_checksums,
                enable_face=self._enable_face,
                enable_landmarker=self._enable_landmarker,
                enable_hands=self._enable_hands,
            )
        if self._inference is None:
            self._inference = InferenceWorker(
                self._latest_slot,
                self._pipeline,
                self._cfg.camera,
                clock=self._clock,
                on_observation=self._handle_observation,
            )
        self._inference.start()
        self._capture.start()
        logger.info("VisionEngine started")

    def stop(self) -> None:
        """Ordered shutdown: stop capture -> stop inference -> close MediaPipe tasks."""
        self._capture.stop()
        if self._inference is not None:
            self._inference.stop()
            self._inference = None
        if self._pipeline is not None:
            self._pipeline.close()
            self._pipeline = None
        self._latest_slot.clear()
        self._preview_slot.clear()
        logger.info("VisionEngine stopped cleanly")

    def __enter__(self) -> VisionEngine:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def set_preview_enabled(self, enabled: bool) -> None:
        self._preview_slot.set_enabled(enabled)

    def pause_capture(self) -> None:
        self._capture.pause()

    def resume_capture(self) -> None:
        self._capture.resume()

    def get_preview_frame(self) -> FramePacket | None:
        return self._preview_slot.peek()

    def start_calibration(self) -> CalibrationProgress:
        with self._lock:
            prog = self._calibrator.start(self._clock.monotonic())
            self._latest_cal_progress = prog
            return prog

    def apply_calibration(self, profile: CalibrationProfile) -> None:
        from dataclasses import replace

        with self._lock:
            self._cfg = replace(self._cfg, calibration=profile)
            self._face_tracker.apply_calibration(profile)
            self._gaze_analyzer.apply_calibration(profile)

    def update_config(self, config: VisionConfig) -> None:
        config.validate()
        with self._lock:
            self._cfg = config
            self._face_tracker.update_config(config.face)
            self._gaze_analyzer.update_config(config.gaze)
            self._gesture_analyzer.update_config(config.gesture)
            if self._pipeline is not None:
                self._pipeline.update_config(config)
            if self._inference is not None:
                self._inference.update_camera_config(config.camera)
            self._capture.reconfigure(config.camera)

    def get_latest_analysis(self) -> VisionFrameAnalysis | None:
        with self._lock:
            return self._latest_analysis

    def get_calibration_progress(self) -> CalibrationProgress | None:
        with self._lock:
            return self._latest_cal_progress

    def get_camera_status(self) -> CameraStatusEvent | None:
        with self._lock:
            return self._latest_cam_status

    def _handle_cam_status(self, evt: CameraStatusEvent) -> None:
        with self._lock:
            self._latest_cam_status = evt

    def _handle_observation(self, obs: VisionObservation) -> None:
        with self._lock:
            # Advance calibration workflow if active
            if self._calibrator.status in (
                CalibrationStatus.WAITING_FOR_SINGLE_FACE,
                CalibrationStatus.SAMPLING,
            ):
                prog = self._calibrator.feed(obs, self._clock.wall_ms())
                self._latest_cal_progress = prog
                if prog.status == CalibrationStatus.COMPLETED and prog.profile is not None:
                    from dataclasses import replace

                    self._cfg = replace(self._cfg, calibration=prog.profile)
                    self._face_tracker.apply_calibration(prog.profile)
                    self._gaze_analyzer.apply_calibration(prog.profile)
                    logger.info(
                        "Calibration completed: anchor=(%.2f,%.2f) base=(yaw=%.1f, pitch=%.1f) light=%s",
                        prog.profile.primary_cx,
                        prog.profile.primary_cy,
                        prog.profile.base_yaw_deg,
                        prog.profile.base_pitch_deg,
                        prog.profile.lighting_condition.value,
                    )

            face_sig = self._face_tracker.update(obs.faces, obs.ts_mono)
            gaze_sig = self._gaze_analyzer.update(
                ts_mono=obs.ts_mono,
                primary_face_present=face_sig.primary_present or (
                    not face_sig.calibrated and obs.face_landmarks_present
                ),
                head_pose=obs.head_pose,
                eye_metrics=obs.eye_metrics,
                frame_quality=obs.diagnostics.quality,
            )
            gest_sig = self._gesture_analyzer.update(obs.hands, obs.ts_mono)

            self._latest_analysis = VisionFrameAnalysis(
                observation=obs,
                face_signal=face_sig,
                gaze_signal=gaze_sig,
                gesture_signal=gest_sig,
            )
