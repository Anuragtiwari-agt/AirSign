"""Multi-rate CPU-only MediaPipe Tasks inference pipeline.

Runs FaceDetector, FaceLandmarker, and HandLandmarker on independent target
cadences within a single thread to avoid CPU oversubscription on laptops.
All models load via model_asset_buffer (SHA-256 verified) with Delegate.CPU.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision as mp_vision

from airsign.core.config import VisionConfig
from airsign.core.errors import ModelLoadError
from airsign.core.events import (
    EyeMetrics,
    FrameDiagnostics,
    HeadPose,
    NormalizedBox,
    Point3D,
    RawFaceDetection,
    RawHandDetection,
    VisionObservation,
)
from airsign.vision.model_loader import (
    MODEL_FACE_DETECTOR,
    MODEL_FACE_LANDMARKER,
    MODEL_HAND_LANDMARKER,
    load_model_buffer,
)
from airsign.vision.pose_math import (
    bbox_from_landmarks,
    extract_eye_metrics,
    head_pose_from_matrix,
    head_pose_from_pnp,
)

logger = logging.getLogger("airsign.vision.pipeline")


class VisionPipeline:
    """Manages local CPU MediaPipe task instances and multi-rate frame scheduling."""

    def __init__(
        self,
        config: VisionConfig,
        *,
        models_dir: Path | None = None,
        verify_checksums: bool = True,
        enable_face: bool = True,
        enable_landmarker: bool = True,
        enable_hands: bool = True,
    ) -> None:
        self._cfg = config
        self._models_dir = models_dir
        self._verify_checksums = verify_checksums
        self._enable_face = enable_face
        self._enable_landmarker = enable_landmarker
        self._enable_hands = enable_hands

        self._face_detector: mp_vision.FaceDetector | None = None
        self._face_landmarker: mp_vision.FaceLandmarker | None = None
        self._hand_landmarker: mp_vision.HandLandmarker | None = None

        self._last_ts_ms: int = 0
        self._last_face_ts: float = -1e9
        self._last_lm_ts: float = -1e9
        self._last_hand_ts: float = -1e9

        # Cache last results between multi-rate scheduler ticks
        self._cached_faces: tuple[RawFaceDetection, ...] = ()
        self._cached_pose: HeadPose | None = None
        self._cached_eyes: EyeMetrics | None = None
        self._cached_lm_bbox: NormalizedBox | None = None
        self._cached_lm_present: bool = False
        self._cached_hands: tuple[RawHandDetection, ...] = ()

        self._init_models()

    def _init_models(self) -> None:
        if self._enable_face and self._cfg.face.enabled:
            try:
                buf = load_model_buffer(
                    MODEL_FACE_DETECTOR,
                    models_dir=self._models_dir,
                    verify_checksum=self._verify_checksums,
                )
                opts = mp_vision.FaceDetectorOptions(
                    base_options=BaseOptions(
                        model_asset_buffer=buf,
                        delegate=BaseOptions.Delegate.CPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    min_detection_confidence=min(
                        self._cfg.face.min_detection_confidence,
                        self._cfg.face.extra_face_min_confidence,
                    ),
                )
                self._face_detector = mp_vision.FaceDetector.create_from_options(opts)
                logger.info("Initialized MediaPipe FaceDetector (CPU)")
            except ModelLoadError:
                raise
            except Exception as exc:
                raise ModelLoadError(f"Failed to initialize FaceDetector: {exc}") from exc

        if self._enable_landmarker and self._cfg.gaze.enabled:
            try:
                buf = load_model_buffer(
                    MODEL_FACE_LANDMARKER,
                    models_dir=self._models_dir,
                    verify_checksum=self._verify_checksums,
                )
                opts = mp_vision.FaceLandmarkerOptions(
                    base_options=BaseOptions(
                        model_asset_buffer=buf,
                        delegate=BaseOptions.Delegate.CPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    num_faces=1,
                    output_face_blendshapes=False,
                    output_facial_transformation_matrixes=True,
                )
                self._face_landmarker = mp_vision.FaceLandmarker.create_from_options(opts)
                logger.info("Initialized MediaPipe FaceLandmarker (CPU)")
            except ModelLoadError:
                raise
            except Exception as exc:
                raise ModelLoadError(f"Failed to initialize FaceLandmarker: {exc}") from exc

        if self._enable_hands and self._cfg.gesture.enabled:
            try:
                buf = load_model_buffer(
                    MODEL_HAND_LANDMARKER,
                    models_dir=self._models_dir,
                    verify_checksum=self._verify_checksums,
                )
                opts = mp_vision.HandLandmarkerOptions(
                    base_options=BaseOptions(
                        model_asset_buffer=buf,
                        delegate=BaseOptions.Delegate.CPU,
                    ),
                    running_mode=mp_vision.RunningMode.VIDEO,
                    num_hands=self._cfg.gesture.max_hands,
                    min_hand_detection_confidence=max(0.35, self._cfg.gesture.min_hand_confidence - 0.1),
                    min_hand_presence_confidence=0.45,
                    min_tracking_confidence=0.45,
                )
                self._hand_landmarker = mp_vision.HandLandmarker.create_from_options(opts)
                logger.info("Initialized MediaPipe HandLandmarker (CPU)")
            except ModelLoadError:
                raise
            except Exception as exc:
                raise ModelLoadError(f"Failed to initialize HandLandmarker: {exc}") from exc

    def update_config(self, config: VisionConfig) -> None:
        """Hot-update scheduler cadences without recreating MediaPipe task handles."""
        self._cfg = config

    def _next_timestamp_ms(self, ts_mono: float) -> int:
        # MediaPipe VIDEO mode strictly requires monotonically increasing int ms timestamps
        ts_ms = max(int(ts_mono * 1000.0), self._last_ts_ms + 1)
        self._last_ts_ms = ts_ms
        return ts_ms

    def process_frame(
        self,
        *,
        seq: int,
        ts_mono: float,
        frame_bgr: Any,
        diagnostics: FrameDiagnostics,
        force_all: bool = False,
        skipped_frames: int = 0,
        effective_fps: float = 0.0,
    ) -> VisionObservation:
        t0 = time.perf_counter()
        h, w = frame_bgr.shape[:2]

        sched = self._cfg.scheduler
        run_face = self._face_detector is not None and (
            force_all or (ts_mono - self._last_face_ts) >= (1.0 / sched.face_hz)
        )
        run_lm = self._face_landmarker is not None and (
            force_all or (ts_mono - self._last_lm_ts) >= (1.0 / sched.landmarker_hz)
        )
        run_hands = self._hand_landmarker is not None and self._cfg.gesture.enabled and (
            force_all or (ts_mono - self._last_hand_ts) >= (1.0 / sched.hand_hz)
        )

        # Single BGR -> RGB conversion shared across all scheduled models
        if run_face or run_lm or run_hands:
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts_ms = self._next_timestamp_ms(ts_mono)
        else:
            mp_image = None
            ts_ms = 0

        if run_face and mp_image is not None and self._face_detector is not None:
            self._last_face_ts = ts_mono
            det_res = self._face_detector.detect_for_video(mp_image, ts_ms)
            parsed_faces: list[RawFaceDetection] = []
            for det in det_res.detections or []:
                bb = det.bounding_box
                score = float(det.categories[0].score) if det.categories else 0.0
                bw = float(bb.width) / max(w, 1)
                bh = float(bb.height) / max(h, 1)
                bcx = (float(bb.origin_x) + float(bb.width) / 2.0) / max(w, 1)
                bcy = (float(bb.origin_y) + float(bb.height) / 2.0) / max(h, 1)
                kps = tuple((float(kp.x), float(kp.y)) for kp in (det.keypoints or []))
                parsed_faces.append(
                    RawFaceDetection(
                        box=NormalizedBox(cx=bcx, cy=bcy, w=bw, h=bh),
                        confidence=round(score, 4),
                        keypoints=kps,
                    )
                )
            self._cached_faces = tuple(parsed_faces)

        if run_lm and mp_image is not None and self._face_landmarker is not None:
            self._last_lm_ts = ts_mono
            lm_res = self._face_landmarker.detect_for_video(mp_image, ts_ms)
            if lm_res.face_landmarks:
                lms = lm_res.face_landmarks[0]
                nose = (float(lms[1].x), float(lms[1].y)) if len(lms) > 1 else None
                if lm_res.facial_transformation_matrixes:
                    self._cached_pose = head_pose_from_matrix(
                        lm_res.facial_transformation_matrixes[0],
                        nose_tip=nose,
                    )
                else:
                    self._cached_pose = head_pose_from_pnp(lms, w, h)
                self._cached_eyes = extract_eye_metrics(lms)
                self._cached_lm_bbox = bbox_from_landmarks(lms)
                self._cached_lm_present = True
            else:
                self._cached_pose = None
                self._cached_eyes = None
                self._cached_lm_bbox = None
                self._cached_lm_present = False

        if run_hands and mp_image is not None and self._hand_landmarker is not None:
            self._last_hand_ts = ts_mono
            h_res = self._hand_landmarker.detect_for_video(mp_image, ts_ms)
            parsed_hands: list[RawHandDetection] = []
            for idx, hand_lms in enumerate(h_res.hand_landmarks or []):
                label = "Unknown"
                score = 0.0
                if h_res.handedness and idx < len(h_res.handedness) and h_res.handedness[idx]:
                    cat = h_res.handedness[idx][0]
                    label = str(cat.category_name or "Unknown")
                    score = float(cat.score)
                pts = tuple(Point3D(x=float(p.x), y=float(p.y), z=float(p.z)) for p in hand_lms)
                parsed_hands.append(RawHandDetection(landmarks=pts, handedness=label, confidence=round(score, 4)))
            self._cached_hands = tuple(parsed_hands)

        inference_ms = (time.perf_counter() - t0) * 1000.0
        return VisionObservation(
            seq=seq,
            ts_mono=ts_mono,
            frame_width=w,
            frame_height=h,
            diagnostics=diagnostics,
            faces=self._cached_faces,
            face_ran=run_face,
            landmarker_ran=run_lm,
            hands_ran=run_hands,
            head_pose=self._cached_pose,
            eye_metrics=self._cached_eyes,
            face_landmarks_present=self._cached_lm_present,
            face_bbox_from_landmarks=self._cached_lm_bbox,
            hands=self._cached_hands,
            inference_ms=round(inference_ms, 2),
            effective_fps=round(effective_fps, 1),
            skipped_frames=skipped_frames,
        )

    def close(self) -> None:
        for name, task in (
            ("FaceDetector", self._face_detector),
            ("FaceLandmarker", self._face_landmarker),
            ("HandLandmarker", self._hand_landmarker),
        ):
            if task is not None:
                try:
                    task.close()
                except Exception as exc:
                    logger.debug("Error closing %s: %s", name, exc)
        self._face_detector = None
        self._face_landmarker = None
        self._hand_landmarker = None
        logger.info("Closed MediaPipe vision pipeline")
