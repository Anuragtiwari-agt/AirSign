"""Validated, immutable configuration dataclasses for AirSign Phase 2 vision engine."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from airsign.core.enums import (
    GestureSensitivity,
    LightingCondition,
    PowerProfile,
)
from airsign.core.errors import ConfigValidationError
from airsign.core.events import CalibrationProfile


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True, slots=True)
class CameraConfig:
    device_index: int = 0
    device_name: str = ""
    width: int = 640
    height: int = 480
    target_fps: int = 15
    mirror_preview: bool = True
    reconnect_initial_s: float = 1.0
    reconnect_max_s: float = 15.0
    consecutive_failures_to_reconnect: int = 5
    dark_luminance_threshold: float = 18.0
    bright_luminance_threshold: float = 240.0
    flat_std_threshold: float = 3.0


@dataclass(frozen=True, slots=True)
class FaceDetectionConfig:
    enabled: bool = True
    min_detection_confidence: float = 0.60
    extra_face_min_confidence: float = 0.55
    # Spatial matching against calibrated primary user anchor
    match_score_threshold: float = 0.32
    max_center_distance: float = 0.35
    scale_ratio_min: float = 0.38
    scale_ratio_max: float = 2.60
    track_ema_alpha: float = 0.45
    # Extra-face (shoulder-surfer) filtering
    extra_face_relative_area: float = 0.18
    extra_face_min_height: float = 0.06
    extra_face_confirm_frames: int = 3
    extra_face_clear_frames: int = 5
    # Temporary face-loss handling
    absence_grace_s: float = 1.5
    # If uncalibrated, do NOT auto-promote the largest face as primary!
    require_calibration_for_primary: bool = True


@dataclass(frozen=True, slots=True)
class GazeConfig:
    enabled: bool = True
    # Head-pose thresholds relative to calibrated neutral baseline (degrees)
    yaw_left_deg: float = -26.0
    yaw_right_deg: float = 26.0
    pitch_down_deg: float = -20.0
    pitch_up_deg: float = 20.0
    hysteresis_deg: float = 5.0
    # Eye openness (Eye Aspect Ratio) threshold
    ear_closed_threshold: float = 0.17
    ear_blink_grace_s: float = 0.45
    # Iris horizontal/vertical normalized offset refinement (secondary signal only)
    use_iris_refinement: bool = True
    iris_weight_deg_h: float = 22.0
    iris_weight_deg_v: float = 18.0
    iris_deadzone_h: float = 0.08
    iris_deadzone_v: float = 0.10
    # Smoothing & timeout
    ema_alpha_slow: float = 0.22
    ema_alpha_fast: float = 0.55
    fast_delta_deg: float = 12.0
    away_timeout_s: float = 3.0


@dataclass(frozen=True, slots=True)
class GestureConfig:
    enabled: bool = True
    sensitivity: GestureSensitivity = GestureSensitivity.MEDIUM
    min_hand_confidence: float = 0.65
    min_palm_ratio: float = 0.085
    finger_angle_deg: float = 142.0
    min_spread_ratio: float = 0.20
    dwell_time_s: float = 0.45
    cooldown_s: float = 2.0
    dropout_tolerance_frames: int = 1
    max_hands: int = 1


@dataclass(frozen=True, slots=True)
class SchedulerConfig:
    power_profile: PowerProfile = PowerProfile.BALANCED
    face_hz: float = 10.0
    landmarker_hz: float = 6.0
    hand_hz: float = 5.0

    @classmethod
    def for_profile(cls, profile: PowerProfile) -> SchedulerConfig:
        if profile == PowerProfile.ECO:
            return cls(power_profile=profile, face_hz=5.0, landmarker_hz=3.0, hand_hz=2.5)
        if profile == PowerProfile.PERFORMANCE:
            return cls(power_profile=profile, face_hz=15.0, landmarker_hz=12.0, hand_hz=8.0)
        return cls(power_profile=PowerProfile.BALANCED, face_hz=10.0, landmarker_hz=6.0, hand_hz=5.0)


@dataclass(frozen=True, slots=True)
class CalibrationConfig:
    target_samples: int = 24
    min_samples: int = 12
    timeout_s: float = 12.0
    max_yaw_spread_deg: float = 10.0
    max_pitch_spread_deg: float = 10.0
    min_luminance: float = 35.0
    max_luminance: float = 235.0
    alignment_offset_warn: float = 0.22


@dataclass(frozen=True, slots=True)
class VisionConfig:
    """Top-level Phase 2 vision configuration."""

    schema_version: int = 1
    camera: CameraConfig = field(default_factory=CameraConfig)
    face: FaceDetectionConfig = field(default_factory=FaceDetectionConfig)
    gaze: GazeConfig = field(default_factory=GazeConfig)
    gesture: GestureConfig = field(default_factory=GestureConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    calibration_cfg: CalibrationConfig = field(default_factory=CalibrationConfig)
    calibration: CalibrationProfile = field(default_factory=CalibrationProfile)

    def validate(self) -> VisionConfig:
        """Validate ranges and raise ConfigValidationError on hard violations."""
        if self.camera.width < 160 or self.camera.height < 120:
            raise ConfigValidationError("Camera resolution must be at least 160x120")
        if self.camera.target_fps < 1 or self.camera.target_fps > 60:
            raise ConfigValidationError("Camera target_fps must be within [1, 60]")
        if not (0.1 <= self.face.min_detection_confidence <= 0.99):
            raise ConfigValidationError("face.min_detection_confidence must be in [0.1, 0.99]")
        if self.gaze.yaw_left_deg >= 0 or self.gaze.yaw_right_deg <= 0:
            raise ConfigValidationError("gaze.yaw_left_deg must be < 0 and yaw_right_deg > 0")
        if self.gaze.pitch_down_deg >= 0 or self.gaze.pitch_up_deg <= 0:
            raise ConfigValidationError("gaze.pitch_down_deg must be < 0 and pitch_up_deg > 0")
        if self.gesture.dwell_time_s < 0.05:
            raise ConfigValidationError("gesture.dwell_time_s must be >= 0.05")
        if self.scheduler.face_hz <= 0 or self.scheduler.landmarker_hz <= 0 or self.scheduler.hand_hz <= 0:
            raise ConfigValidationError("Scheduler frequencies must be > 0")
        return self

    def with_gesture_sensitivity(self, sensitivity: GestureSensitivity) -> VisionConfig:
        from dataclasses import replace

        presets = {
            GestureSensitivity.LOW: dict(min_hand_confidence=0.78, finger_angle_deg=154.0, min_palm_ratio=0.115, dwell_time_s=0.65, cooldown_s=2.5),
            GestureSensitivity.MEDIUM: dict(min_hand_confidence=0.65, finger_angle_deg=142.0, min_palm_ratio=0.085, dwell_time_s=0.45, cooldown_s=2.0),
            GestureSensitivity.HIGH: dict(min_hand_confidence=0.52, finger_angle_deg=132.0, min_palm_ratio=0.065, dwell_time_s=0.28, cooldown_s=1.5),
        }
        return replace(self, gesture=replace(self.gesture, sensitivity=sensitivity, **presets[sensitivity]))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["gesture"]["sensitivity"] = self.gesture.sensitivity.value
        data["scheduler"]["power_profile"] = self.scheduler.power_profile.value
        data["calibration"]["lighting_condition"] = self.calibration.lighting_condition.value
        return data

    def save_json(self, path: Path) -> None:
        """Atomically save VisionConfig JSON with tmp+fsync+replace."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        payload = json.dumps(self.to_dict(), indent=2)
        with tmp.open("w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            import os

            os.fsync(f.fileno())
        tmp.replace(path)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VisionConfig:
        def _pick(section: dict[str, Any], dc_cls: type[Any]) -> dict[str, Any]:
            allowed = dc_cls.__dataclass_fields__.keys()
            return {k: v for k, v in section.items() if k in allowed}

        cam_d = _pick(data.get("camera", {}), CameraConfig)
        face_d = _pick(data.get("face", {}), FaceDetectionConfig)
        gaze_d = _pick(data.get("gaze", {}), GazeConfig)
        gest_d = _pick(data.get("gesture", {}), GestureConfig)
        if "sensitivity" in gest_d:
            gest_d["sensitivity"] = GestureSensitivity(gest_d["sensitivity"])
        sched_d = _pick(data.get("scheduler", {}), SchedulerConfig)
        if "power_profile" in sched_d:
            sched_d["power_profile"] = PowerProfile(sched_d["power_profile"])
        cal_cfg_d = _pick(data.get("calibration_cfg", {}), CalibrationConfig)
        cal_d = _pick(data.get("calibration", {}), CalibrationProfile)
        if "lighting_condition" in cal_d:
            cal_d["lighting_condition"] = LightingCondition(cal_d["lighting_condition"])

        return cls(
            schema_version=int(data.get("schema_version", 1)),
            camera=CameraConfig(**cam_d),
            face=FaceDetectionConfig(**face_d),
            gaze=GazeConfig(**gaze_d),
            gesture=GestureConfig(**gest_d),
            scheduler=SchedulerConfig(**sched_d),
            calibration_cfg=CalibrationConfig(**cal_cfg_d),
            calibration=CalibrationProfile(**cal_d),
        ).validate()

    @classmethod
    def load_json(cls, path: Path) -> VisionConfig:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_dict(raw)


def clamp_angle(val: float) -> float:
    return _clamp(val, -180.0, 180.0)
