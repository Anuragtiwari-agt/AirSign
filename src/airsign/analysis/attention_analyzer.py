"""AirSign 2.0 attention analyzer: coarse gaze, head pose, blink rate, & eye closure.

Epistemic honesty note:
  Consumer RGB webcams (480p-720p) cannot measure exact screen-pixel fixation.
  This module combines smoothed head pose, optional secondary iris offset, and
  Eye Aspect Ratio (EAR) hysteresis into coarse attention states and returns
  UNCERTAIN whenever lighting, obstruction, freeze, or missing landmarks make
  the measurement unreliable.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from airsign.core.config import GazeConfig
from airsign.core.enums import FrameQuality, GazeDirection
from airsign.core.events import CalibrationProfile, EyeMetrics, GazeSignal, HeadPose
from airsign.privacy.gaze_analyzer import GazeAnalyzer

_DEGRADED_QUALITIES = frozenset(
    {
        FrameQuality.DARK_OR_COVERED,
        FrameQuality.OVEREXPOSED,
        FrameQuality.FLAT_SIGNAL,
        FrameQuality.FROZEN,
    }
)


@dataclass(frozen=True, slots=True)
class AttentionResult:
    """Immutable attention analysis snapshot for a single timestamp."""

    gaze: GazeSignal
    attention_score: float  # [0.0 .. 1.0]
    is_blinking: bool
    blink_detected: bool  # True on single frame when blink completes
    blink_count: int
    blinks_per_min: float
    eyes_closed: bool
    eye_closure_duration_s: float
    is_uncertain: bool
    note: str = "Coarse head-pose + iris estimate — not exact monitor fixation"


class AttentionAnalyzer:
    """Wraps GazeAnalyzer with EAR hysteresis blink counting & sustained eye closure."""

    def __init__(
        self,
        config: GazeConfig | None = None,
        calibration: CalibrationProfile | None = None,
        *,
        blink_close_ear: float | None = None,
        blink_open_ear: float | None = None,
        max_blink_duration_s: float = 0.60,
        blink_window_s: float = 60.0,
    ) -> None:
        self._cfg = config if config is not None else GazeConfig()
        self._gaze = GazeAnalyzer(self._cfg, calibration)
        self._blink_close_ear = (
            blink_close_ear if blink_close_ear is not None else self._cfg.ear_closed_threshold
        )
        self._blink_open_ear = (
            blink_open_ear
            if blink_open_ear is not None
            else max(self._blink_close_ear + 0.04, 0.21)
        )
        self._max_blink_duration_s = max_blink_duration_s
        self._blink_window_s = max(5.0, blink_window_s)

        self._started_ts: float | None = None
        self._blink_down_ts: float | None = None
        self._closure_since_ts: float | None = None
        self._is_blinking: bool = False
        self._blink_count: int = 0
        self._blink_timestamps: deque[float] = deque()

    def update_config(self, config: GazeConfig) -> None:
        self._cfg = config
        self._gaze.update_config(config)

    def apply_calibration(self, calibration: CalibrationProfile) -> None:
        self._gaze.apply_calibration(calibration)
        self.reset()

    def reset(self) -> None:
        self._gaze.reset()
        self._started_ts = None
        self._blink_down_ts = None
        self._closure_since_ts = None
        self._is_blinking = False
        self._blink_count = 0
        self._blink_timestamps.clear()

    def _compute_bpm(self, ts_mono: float) -> float:
        cutoff = ts_mono - self._blink_window_s
        while self._blink_timestamps and self._blink_timestamps[0] < cutoff:
            self._blink_timestamps.popleft()
        if not self._blink_timestamps:
            return 0.0
        elapsed = (ts_mono - self._started_ts) if self._started_ts is not None else self._blink_window_s
        denom = max(min(elapsed, self._blink_window_s), 15.0)
        return round(len(self._blink_timestamps) * 60.0 / denom, 1)

    def _score_attention(self, gaze: GazeSignal, eyes_closed: bool, degraded: bool) -> float:
        if degraded or not self._cfg.enabled:
            return 0.0
        if gaze.direction == GazeDirection.FACE_NOT_VISIBLE:
            return 0.0
        if gaze.direction == GazeDirection.UNCERTAIN:
            return 0.25 if eyes_closed else 0.0
        if gaze.direction == GazeDirection.LOOKING_AT_SCREEN:
            if eyes_closed:
                return 0.20
            yaw_norm = abs((gaze.yaw_rel_deg or 0.0) / max(abs(self._cfg.yaw_left_deg), 1.0))
            pitch_norm = abs((gaze.pitch_rel_deg or 0.0) / max(abs(self._cfg.pitch_down_deg), 1.0))
            excursion = min(1.0, max(yaw_norm, pitch_norm))
            return round(max(0.55, 1.0 - 0.30 * excursion), 3)

        # Directional looking-away decays smoothly with away_duration_s
        decay = min(1.0, gaze.away_duration_s / max(self._cfg.away_timeout_s, 0.5))
        return round(max(0.0, 0.45 * (1.0 - decay)), 3)

    def update(
        self,
        *,
        ts_mono: float,
        primary_face_present: bool,
        head_pose: HeadPose | None,
        eye_metrics: EyeMetrics | None,
        frame_quality: FrameQuality = FrameQuality.OK,
    ) -> AttentionResult:
        if self._started_ts is None:
            self._started_ts = ts_mono

        degraded = frame_quality in _DEGRADED_QUALITIES

        # If frame is FROZEN (or any degraded quality), force UNCERTAIN without corrupting blink timers
        if degraded and primary_face_present:
            gaze = self._gaze.update(
                ts_mono=ts_mono,
                primary_face_present=True,
                head_pose=None,
                eye_metrics=None,
                frame_quality=FrameQuality.DARK_OR_COVERED
                if frame_quality == FrameQuality.FROZEN
                else frame_quality,
            )
            gaze_out = GazeSignal(
                ts_mono=gaze.ts_mono,
                direction=GazeDirection.UNCERTAIN,
                raw_direction=GazeDirection.UNCERTAIN,
                yaw_deg=gaze.yaw_deg,
                pitch_deg=gaze.pitch_deg,
                roll_deg=gaze.roll_deg,
                yaw_rel_deg=None,
                pitch_rel_deg=None,
                horizontal_gaze_offset=None,
                vertical_gaze_offset=None,
                eye_openness_ear=None,
                eyes_likely_closed=False,
                away_duration_s=0.0,
                looking_away_confirmed=False,
                calibrated=gaze.calibrated,
                confidence_note=f"Frame quality degraded ({frame_quality.value})",
            )
            self._blink_down_ts = None
            self._closure_since_ts = None
            self._is_blinking = False
            return AttentionResult(
                gaze=gaze_out,
                attention_score=0.0,
                is_blinking=False,
                blink_detected=False,
                blink_count=self._blink_count,
                blinks_per_min=self._compute_bpm(ts_mono),
                eyes_closed=False,
                eye_closure_duration_s=0.0,
                is_uncertain=True,
                note=gaze_out.confidence_note,
            )

        gaze = self._gaze.update(
            ts_mono=ts_mono,
            primary_face_present=primary_face_present,
            head_pose=head_pose,
            eye_metrics=eye_metrics,
            frame_quality=frame_quality,
        )

        blink_detected = False
        eyes_closed = False
        closure_dur = 0.0
        ear = eye_metrics.mean_ear if eye_metrics is not None else None

        if not primary_face_present or ear is None or not self._cfg.enabled:
            self._blink_down_ts = None
            self._closure_since_ts = None
            self._is_blinking = False
        else:
            # Hysteresis blink & sustained closure tracker
            if ear <= self._blink_close_ear:
                if self._closure_since_ts is None:
                    self._closure_since_ts = ts_mono
                closure_dur = max(0.0, ts_mono - self._closure_since_ts)
                eyes_closed = closure_dur >= self._cfg.ear_blink_grace_s
                if not self._is_blinking:
                    self._is_blinking = True
                    self._blink_down_ts = ts_mono
            elif ear >= self._blink_open_ear:
                if self._is_blinking and self._blink_down_ts is not None:
                    dur = max(0.0, ts_mono - self._blink_down_ts)
                    if dur <= self._max_blink_duration_s:
                        self._blink_count += 1
                        self._blink_timestamps.append(ts_mono)
                        blink_detected = True
                self._is_blinking = False
                self._blink_down_ts = None
                self._closure_since_ts = None
            else:
                # Inside hysteresis band: preserve ongoing closure timer if already closed
                if self._closure_since_ts is not None:
                    closure_dur = max(0.0, ts_mono - self._closure_since_ts)
                    eyes_closed = closure_dur >= self._cfg.ear_blink_grace_s

        bpm = self._compute_bpm(ts_mono)
        is_uncertain = gaze.direction == GazeDirection.UNCERTAIN or degraded
        score = self._score_attention(gaze, eyes_closed, degraded)
        return AttentionResult(
            gaze=gaze,
            attention_score=score,
            is_blinking=self._is_blinking,
            blink_detected=blink_detected,
            blink_count=self._blink_count,
            blinks_per_min=bpm,
            eyes_closed=eyes_closed,
            eye_closure_duration_s=round(closure_dur, 2),
            is_uncertain=is_uncertain,
            note=gaze.confidence_note,
        )
