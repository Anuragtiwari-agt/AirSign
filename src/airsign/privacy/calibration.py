"""Calibration workflow establishing primary user, head pose, eyes, alignment, and lighting."""

from __future__ import annotations

import statistics

from airsign.core.config import CalibrationConfig
from airsign.core.enums import CalibrationStatus, LightingCondition
from airsign.core.events import (
    CalibrationProfile,
    CalibrationProgress,
    VisionObservation,
)


def _trimmed_median(values: list[float], trim_fraction: float = 0.15) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = int(len(ordered) * trim_fraction)
    if k > 0 and len(ordered) - 2 * k >= 3:
        ordered = ordered[k:-k]
    return float(statistics.median(ordered))


def classify_lighting(mean_luminance: float, luminance_std: float, cfg: CalibrationConfig) -> LightingCondition:
    if mean_luminance < 18.0:
        return LightingCondition.DARK
    if mean_luminance < cfg.min_luminance:
        return LightingCondition.DIM
    if mean_luminance > cfg.max_luminance:
        return LightingCondition.BRIGHT
    if luminance_std > 78.0:
        return LightingCondition.UNEVEN
    return LightingCondition.OPTIMAL


def alignment_hint(cx: float, cy: float, warn_offset: float) -> str:
    dx = cx - 0.5
    dy = cy - 0.48
    parts: list[str] = []
    if abs(dx) > warn_offset:
        parts.append("camera slightly left" if dx > 0 else "camera slightly right")
    if abs(dy) > warn_offset:
        parts.append("camera slightly high" if dy > 0 else "camera slightly low")
    return "OK — well aligned" if not parts else "Note: " + ", ".join(parts)


class CalibrationWorkflow:
    """Stateful multi-sample calibrator for primary user identity and baseline geometry."""

    def __init__(self, config: CalibrationConfig) -> None:
        self._cfg = config
        self._status = CalibrationStatus.NOT_STARTED
        self._start_ts: float | None = None
        self._cx_samples: list[float] = []
        self._cy_samples: list[float] = []
        self._w_samples: list[float] = []
        self._h_samples: list[float] = []
        self._yaw_samples: list[float] = []
        self._pitch_samples: list[float] = []
        self._roll_samples: list[float] = []
        self._iris_h_samples: list[float] = []
        self._iris_v_samples: list[float] = []
        self._ear_samples: list[float] = []
        self._lum_samples: list[float] = []
        self._std_samples: list[float] = []
        self._last_profile: CalibrationProfile | None = None

    @property
    def status(self) -> CalibrationStatus:
        return self._status

    @property
    def last_profile(self) -> CalibrationProfile | None:
        return self._last_profile

    def start(self, ts_mono: float) -> CalibrationProgress:
        """Start or restart calibration (also serves as recalibration)."""
        self._status = CalibrationStatus.WAITING_FOR_SINGLE_FACE
        self._start_ts = ts_mono
        self._cx_samples.clear()
        self._cy_samples.clear()
        self._w_samples.clear()
        self._h_samples.clear()
        self._yaw_samples.clear()
        self._pitch_samples.clear()
        self._roll_samples.clear()
        self._iris_h_samples.clear()
        self._iris_v_samples.clear()
        self._ear_samples.clear()
        self._lum_samples.clear()
        self._std_samples.clear()
        self._last_profile = None
        return CalibrationProgress(
            status=self._status,
            progress=0.0,
            samples_collected=0,
            samples_required=self._cfg.target_samples,
            message="Look naturally at the center of your screen with only your face visible.",
        )

    def reset(self) -> None:
        self._status = CalibrationStatus.NOT_STARTED
        self._start_ts = None
        self._last_profile = None

    def feed(self, obs: VisionObservation, wall_ms: int) -> CalibrationProgress:
        if self._status in (CalibrationStatus.NOT_STARTED, CalibrationStatus.COMPLETED, CalibrationStatus.FAILED):
            return CalibrationProgress(
                status=self._status,
                progress=1.0 if self._status == CalibrationStatus.COMPLETED else 0.0,
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="Calibration complete." if self._status == CalibrationStatus.COMPLETED else "Calibration inactive.",
                profile=self._last_profile,
            )

        lighting = classify_lighting(obs.diagnostics.mean_luminance, obs.diagnostics.luminance_std, self._cfg)

        if self._start_ts is not None and (obs.ts_mono - self._start_ts) > self._cfg.timeout_s:
            if len(self._yaw_samples) >= self._cfg.min_samples:
                return self._finalize(lighting, wall_ms)
            self._status = CalibrationStatus.FAILED
            return CalibrationProgress(
                status=CalibrationStatus.FAILED,
                progress=len(self._yaw_samples) / max(self._cfg.target_samples, 1),
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="Calibration timed out — ensure good lighting and keep only your face centered.",
                lighting_condition=lighting,
            )

        if lighting == LightingCondition.DARK:
            return CalibrationProgress(
                status=CalibrationStatus.WAITING_FOR_SINGLE_FACE,
                progress=len(self._yaw_samples) / max(self._cfg.target_samples, 1),
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="Scene is too dark or camera is covered — improve lighting.",
                lighting_condition=lighting,
            )

        # Require EXACTLY 1 face so primary user cannot be ambiguously selected!
        if len(obs.faces) == 0 and obs.face_ran:
            return CalibrationProgress(
                status=CalibrationStatus.WAITING_FOR_SINGLE_FACE,
                progress=len(self._yaw_samples) / max(self._cfg.target_samples, 1),
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="No face detected — step into view.",
                lighting_condition=lighting,
            )
        if len(obs.faces) > 1:
            return CalibrationProgress(
                status=CalibrationStatus.WAITING_FOR_SINGLE_FACE,
                progress=len(self._yaw_samples) / max(self._cfg.target_samples, 1),
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="Multiple faces detected — ask others to step out of frame during calibration.",
                lighting_condition=lighting,
            )

        # Only record full valid sample when head pose landmarks are available
        if obs.head_pose is not None and (len(obs.faces) == 1 or obs.face_bbox_from_landmarks is not None):
            box = obs.faces[0].box if len(obs.faces) == 1 else obs.face_bbox_from_landmarks
            assert box is not None
            self._status = CalibrationStatus.SAMPLING
            self._cx_samples.append(box.cx)
            self._cy_samples.append(box.cy)
            self._w_samples.append(box.w)
            self._h_samples.append(box.h)
            self._yaw_samples.append(obs.head_pose.yaw_deg)
            self._pitch_samples.append(obs.head_pose.pitch_deg)
            self._roll_samples.append(obs.head_pose.roll_deg)
            self._lum_samples.append(obs.diagnostics.mean_luminance)
            self._std_samples.append(obs.diagnostics.luminance_std)
            if obs.eye_metrics is not None:
                if obs.eye_metrics.mean_iris_h_ratio is not None:
                    self._iris_h_samples.append(obs.eye_metrics.mean_iris_h_ratio)
                if obs.eye_metrics.mean_iris_v_ratio is not None:
                    self._iris_v_samples.append(obs.eye_metrics.mean_iris_v_ratio)
                if obs.eye_metrics.mean_ear is not None:
                    self._ear_samples.append(obs.eye_metrics.mean_ear)

        n = len(self._yaw_samples)
        if n >= self._cfg.target_samples:
            return self._finalize(lighting, wall_ms)

        hint = alignment_hint(self._cx_samples[-1], self._cy_samples[-1], self._cfg.alignment_offset_warn) if self._cx_samples else ""
        return CalibrationProgress(
            status=self._status,
            progress=min(1.0, n / max(self._cfg.target_samples, 1)),
            samples_collected=n,
            samples_required=self._cfg.target_samples,
            message="Hold still and look naturally at the center of your screen...",
            lighting_condition=lighting,
            alignment_hint=hint,
        )

    def _finalize(self, lighting: LightingCondition, wall_ms: int) -> CalibrationProgress:
        yaw_med = _trimmed_median(self._yaw_samples)
        pitch_med = _trimmed_median(self._pitch_samples)
        roll_med = _trimmed_median(self._roll_samples)

        yaw_spread = max(self._yaw_samples) - min(self._yaw_samples)
        pitch_spread = max(self._pitch_samples) - min(self._pitch_samples)
        # Allow minor head sway but flag extreme movement as failed recalibration
        if yaw_spread > self._cfg.max_yaw_spread_deg * 2.5 or pitch_spread > self._cfg.max_pitch_spread_deg * 2.5:
            self._status = CalibrationStatus.FAILED
            return CalibrationProgress(
                status=CalibrationStatus.FAILED,
                progress=0.0,
                samples_collected=len(self._yaw_samples),
                samples_required=self._cfg.target_samples,
                message="Too much head movement during calibration — please try again while looking steady.",
                lighting_condition=lighting,
            )

        cx = _trimmed_median(self._cx_samples)
        cy = _trimmed_median(self._cy_samples)
        w = _trimmed_median(self._w_samples)
        h = _trimmed_median(self._h_samples)
        mean_lum = _trimmed_median(self._lum_samples)
        mean_std = _trimmed_median(self._std_samples)
        final_lighting = classify_lighting(mean_lum, mean_std, self._cfg)
        hint = alignment_hint(cx, cy, self._cfg.alignment_offset_warn)

        profile = CalibrationProfile(
            calibrated=True,
            primary_cx=round(cx, 4),
            primary_cy=round(cy, 4),
            primary_w=round(w, 4),
            primary_h=round(h, 4),
            primary_area=round(w * h, 5),
            base_yaw_deg=round(yaw_med, 2),
            base_pitch_deg=round(pitch_med, 2),
            base_roll_deg=round(roll_med, 2),
            base_iris_h_ratio=round(_trimmed_median(self._iris_h_samples) if self._iris_h_samples else 0.5, 4),
            base_iris_v_ratio=round(_trimmed_median(self._iris_v_samples) if self._iris_v_samples else 0.5, 4),
            base_ear=round(_trimmed_median(self._ear_samples) if self._ear_samples else 0.28, 4),
            camera_alignment_dx=round(cx - 0.5, 4),
            camera_alignment_dy=round(cy - 0.48, 4),
            camera_alignment_hint=hint,
            mean_luminance=round(mean_lum, 1),
            lighting_condition=final_lighting,
            sample_count=len(self._yaw_samples),
            calibrated_at_wall_ms=wall_ms,
        )
        self._last_profile = profile
        self._status = CalibrationStatus.COMPLETED
        return CalibrationProgress(
            status=CalibrationStatus.COMPLETED,
            progress=1.0,
            samples_collected=len(self._yaw_samples),
            samples_required=self._cfg.target_samples,
            message="Calibration complete!",
            lighting_condition=final_lighting,
            alignment_hint=hint,
            profile=profile,
        )
