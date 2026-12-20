"""Immutable event & observation DTOs exchanged between AirSign subsystems."""

from __future__ import annotations

from dataclasses import dataclass

from airsign.core.enums import (
    CalibrationStatus,
    CameraState,
    FrameQuality,
    GazeDirection,
    GestureType,
    LightingCondition,
    PrimaryTrackState,
)


@dataclass(frozen=True, slots=True)
class CameraDeviceInfo:
    index: int
    name: str
    backend: str = "DSHOW"


@dataclass(frozen=True, slots=True)
class FrameDiagnostics:
    width: int
    height: int
    mean_luminance: float
    luminance_std: float
    contrast_score: float
    quality: FrameQuality


@dataclass(frozen=True, slots=True)
class CameraStatusEvent:
    state: CameraState
    device_index: int
    device_name: str
    actual_fps: float
    width: int
    height: int
    mean_luminance: float
    quality: FrameQuality
    error_message: str | None = None
    ts_mono: float = 0.0


@dataclass(frozen=True, slots=True)
class NormalizedBox:
    """Normalized [0..1] axis-aligned bounding box in image coordinates."""

    cx: float
    cy: float
    w: float
    h: float

    @property
    def x1(self) -> float:
        return max(0.0, self.cx - self.w / 2.0)

    @property
    def y1(self) -> float:
        return max(0.0, self.cy - self.h / 2.0)

    @property
    def x2(self) -> float:
        return min(1.0, self.cx + self.w / 2.0)

    @property
    def y2(self) -> float:
        return min(1.0, self.cy + self.h / 2.0)

    @property
    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)


@dataclass(frozen=True, slots=True)
class Point3D:
    x: float
    y: float
    z: float = 0.0


@dataclass(frozen=True, slots=True)
class RawFaceDetection:
    box: NormalizedBox
    confidence: float
    # Optional key points (normalized x, y) returned by BlazeFace (e.g., eyes, nose)
    keypoints: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True, slots=True)
class EyeMetrics:
    """Eye openness & normalized iris displacement derived from Face Landmarker."""

    left_ear: float | None = None
    right_ear: float | None = None
    mean_ear: float | None = None
    left_iris_h_ratio: float | None = None
    right_iris_h_ratio: float | None = None
    left_iris_v_ratio: float | None = None
    right_iris_v_ratio: float | None = None
    mean_iris_h_ratio: float | None = None
    mean_iris_v_ratio: float | None = None
    left_eye_landmarks: tuple[tuple[float, float], ...] = ()
    right_eye_landmarks: tuple[tuple[float, float], ...] = ()
    left_iris_center: tuple[float, float] | None = None
    right_iris_center: tuple[float, float] | None = None


@dataclass(frozen=True, slots=True)
class HeadPose:
    """Euler orientation in degrees using intuitive user-centric conventions.

    yaw > 0  -> looking RIGHT (user's right in screen frame)
    yaw < 0  -> looking LEFT
    pitch > 0 -> looking UP
    pitch < 0 -> looking DOWN
    roll > 0 -> head tilted clockwise
    """

    yaw_deg: float
    pitch_deg: float
    roll_deg: float
    source: str = "matrix"  # "matrix" | "pnp"
    nose_tip: tuple[float, float] | None = None
    rotation_matrix: tuple[float, ...] | None = None  # row-major 3x3 for optional axis drawing


@dataclass(frozen=True, slots=True)
class RawHandDetection:
    landmarks: tuple[Point3D, ...]  # 21 normalized MediaPipe hand landmarks
    handedness: str  # "Left" | "Right" | "Unknown"
    confidence: float


@dataclass(frozen=True, slots=True)
class VisionObservation:
    """Single immutable CV output package emitted by AirSign-Inference."""

    seq: int
    ts_mono: float
    frame_width: int
    frame_height: int
    diagnostics: FrameDiagnostics
    faces: tuple[RawFaceDetection, ...]
    face_ran: bool
    landmarker_ran: bool
    hands_ran: bool
    head_pose: HeadPose | None = None
    eye_metrics: EyeMetrics | None = None
    face_landmarks_present: bool = False
    face_bbox_from_landmarks: NormalizedBox | None = None
    hands: tuple[RawHandDetection, ...] = ()
    inference_ms: float = 0.0
    effective_fps: float = 0.0
    skipped_frames: int = 0


@dataclass(frozen=True, slots=True)
class TrackedFace:
    track_id: int
    box: NormalizedBox
    confidence: float
    is_primary: bool


@dataclass(frozen=True, slots=True)
class FaceTrackingSignal:
    ts_mono: float
    state: PrimaryTrackState
    calibrated: bool
    primary_present: bool
    primary_face: TrackedFace | None
    extra_faces: tuple[TrackedFace, ...]
    extra_face_count_raw: int
    extra_face_confirmed: bool
    loss_duration_s: float
    absence_confirmed: bool
    all_detected_count: int


@dataclass(frozen=True, slots=True)
class GazeSignal:
    ts_mono: float
    direction: GazeDirection
    raw_direction: GazeDirection
    yaw_deg: float | None
    pitch_deg: float | None
    roll_deg: float | None
    yaw_rel_deg: float | None
    pitch_rel_deg: float | None
    horizontal_gaze_offset: float | None
    vertical_gaze_offset: float | None
    eye_openness_ear: float | None
    eyes_likely_closed: bool
    away_duration_s: float
    looking_away_confirmed: bool
    calibrated: bool
    confidence_note: str


@dataclass(frozen=True, slots=True)
class GestureSignal:
    ts_mono: float
    hand_present: bool
    gesture: GestureType
    confidence: float
    dwell_progress: float  # [0.0..1.0]
    triggered: bool  # True on single rising edge when dwell completes
    instant_privacy_trigger: bool
    cooldown_remaining_s: float
    reason: str = ""


@dataclass(frozen=True, slots=True)
class CalibrationProfile:
    """Calibration-derived baseline for primary user identity & normal viewing pose."""

    calibrated: bool = False
    # Spatial anchor for primary user (avoids assuming largest face is primary!)
    primary_cx: float = 0.5
    primary_cy: float = 0.48
    primary_w: float = 0.25
    primary_h: float = 0.35
    primary_area: float = 0.0875
    # Normal head orientation baseline (degrees)
    base_yaw_deg: float = 0.0
    base_pitch_deg: float = 0.0
    base_roll_deg: float = 0.0
    # Normal eye/iris baseline (normalized ratios inside eye box)
    base_iris_h_ratio: float = 0.5
    base_iris_v_ratio: float = 0.5
    base_ear: float = 0.28
    # Camera alignment & lighting snapshot
    camera_alignment_dx: float = 0.0
    camera_alignment_dy: float = 0.0
    camera_alignment_hint: str = "OK"
    mean_luminance: float = 128.0
    lighting_condition: LightingCondition = LightingCondition.OPTIMAL
    sample_count: int = 0
    calibrated_at_wall_ms: int | None = None


@dataclass(frozen=True, slots=True)
class CalibrationProgress:
    status: CalibrationStatus
    progress: float  # [0.0..1.0]
    samples_collected: int
    samples_required: int
    message: str
    lighting_condition: LightingCondition = LightingCondition.OPTIMAL
    alignment_hint: str = ""
    profile: CalibrationProfile | None = None


@dataclass(frozen=True, slots=True)
class VisionFrameAnalysis:
    """Aggregated Phase 2 analysis snapshot combining all CV analyzers."""

    observation: VisionObservation
    face_signal: FaceTrackingSignal
    gaze_signal: GazeSignal
    gesture_signal: GestureSignal
