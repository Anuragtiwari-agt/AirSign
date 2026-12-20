"""Head-pose & normalized eye-gaze estimator with smoothing, hysteresis, and EAR.

Honesty note:
  Consumer RGB webcams (480p-720p) cannot accurately determine exact screen pixel
  fixation. AirSign classifies coarse head orientation + secondary iris offset
  into 7 robust states relative to the user's calibrated baseline.
"""

from __future__ import annotations

from airsign.core.config import GazeConfig
from airsign.core.enums import FrameQuality, GazeDirection
from airsign.core.events import CalibrationProfile, EyeMetrics, GazeSignal, HeadPose


class GazeAnalyzer:
    """Classifies user screen attention using smoothed head pose + iris offset + EAR."""

    def __init__(self, config: GazeConfig, calibration: CalibrationProfile | None = None) -> None:
        self._cfg = config
        self._cal = calibration if calibration is not None else CalibrationProfile()
        self._smooth_yaw: float | None = None
        self._smooth_pitch: float | None = None
        self._smooth_roll: float | None = None
        self._smooth_iris_h: float | None = None
        self._smooth_iris_v: float | None = None
        self._current_dir: GazeDirection = GazeDirection.UNCERTAIN
        self._away_start_ts: float | None = None
        self._eyes_closed_since: float | None = None

    def update_config(self, config: GazeConfig) -> None:
        self._cfg = config

    def apply_calibration(self, calibration: CalibrationProfile) -> None:
        self._cal = calibration
        self.reset()

    def reset(self) -> None:
        self._smooth_yaw = None
        self._smooth_pitch = None
        self._smooth_roll = None
        self._smooth_iris_h = None
        self._smooth_iris_v = None
        self._current_dir = GazeDirection.UNCERTAIN
        self._away_start_ts = None
        self._eyes_closed_since = None

    def _adaptive_ema(self, prev: float | None, raw: float) -> float:
        if prev is None:
            return raw
        delta = abs(raw - prev)
        alpha = self._cfg.ema_alpha_fast if delta >= self._cfg.fast_delta_deg else self._cfg.ema_alpha_slow
        return alpha * raw + (1.0 - alpha) * prev

    def _simple_ema(self, prev: float | None, raw: float, alpha: float = 0.35) -> float:
        if prev is None:
            return raw
        return alpha * raw + (1.0 - alpha) * prev

    def _classify_with_hysteresis(self, yaw_eff: float, pitch_eff: float) -> GazeDirection:
        h = self._cfg.hysteresis_deg
        t_left = self._cfg.yaw_left_deg
        t_right = self._cfg.yaw_right_deg
        t_down = self._cfg.pitch_down_deg
        t_up = self._cfg.pitch_up_deg

        # If currently away in a specific direction, require crossing inside (threshold - hysteresis)
        if self._current_dir == GazeDirection.LOOKING_LEFT and yaw_eff < t_left + h:
            return GazeDirection.LOOKING_LEFT
        if self._current_dir == GazeDirection.LOOKING_RIGHT and yaw_eff > t_right - h:
            return GazeDirection.LOOKING_RIGHT
        if self._current_dir == GazeDirection.LOOKING_DOWN and pitch_eff < t_down + h:
            return GazeDirection.LOOKING_DOWN
        if self._current_dir == GazeDirection.LOOKING_UP and pitch_eff > t_up - h:
            return GazeDirection.LOOKING_UP

        # Normalized excursion score selects the dominant axis when multiple exceed threshold
        scores: list[tuple[float, GazeDirection]] = []
        if yaw_eff <= t_left:
            scores.append((abs(yaw_eff / t_left), GazeDirection.LOOKING_LEFT))
        elif yaw_eff >= t_right:
            scores.append((abs(yaw_eff / t_right), GazeDirection.LOOKING_RIGHT))

        if pitch_eff <= t_down:
            scores.append((abs(pitch_eff / t_down), GazeDirection.LOOKING_DOWN))
        elif pitch_eff >= t_up:
            scores.append((abs(pitch_eff / t_up), GazeDirection.LOOKING_UP))

        if not scores:
            return GazeDirection.LOOKING_AT_SCREEN
        scores.sort(key=lambda pair: pair[0], reverse=True)
        return scores[0][1]

    def update(
        self,
        *,
        ts_mono: float,
        primary_face_present: bool,
        head_pose: HeadPose | None,
        eye_metrics: EyeMetrics | None,
        frame_quality: FrameQuality = FrameQuality.OK,
    ) -> GazeSignal:
        if not self._cfg.enabled:
            return GazeSignal(
                ts_mono=ts_mono,
                direction=GazeDirection.UNCERTAIN,
                raw_direction=GazeDirection.UNCERTAIN,
                yaw_deg=None,
                pitch_deg=None,
                roll_deg=None,
                yaw_rel_deg=None,
                pitch_rel_deg=None,
                horizontal_gaze_offset=None,
                vertical_gaze_offset=None,
                eye_openness_ear=None,
                eyes_likely_closed=False,
                away_duration_s=0.0,
                looking_away_confirmed=False,
                calibrated=self._cal.calibrated,
                confidence_note="Gaze module disabled",
            )

        # Distinguish poor frame quality vs missing face vs missing pose landmarks
        if not primary_face_present:
            self._current_dir = GazeDirection.FACE_NOT_VISIBLE
            self._away_start_ts = None
            return GazeSignal(
                ts_mono=ts_mono,
                direction=GazeDirection.FACE_NOT_VISIBLE,
                raw_direction=GazeDirection.FACE_NOT_VISIBLE,
                yaw_deg=None,
                pitch_deg=None,
                roll_deg=None,
                yaw_rel_deg=None,
                pitch_rel_deg=None,
                horizontal_gaze_offset=None,
                vertical_gaze_offset=None,
                eye_openness_ear=None,
                eyes_likely_closed=False,
                away_duration_s=0.0,
                looking_away_confirmed=False,
                calibrated=self._cal.calibrated,
                confidence_note="Primary face not visible",
            )

        if frame_quality in (FrameQuality.DARK_OR_COVERED, FrameQuality.FLAT_SIGNAL, FrameQuality.OVEREXPOSED):
            self._current_dir = GazeDirection.UNCERTAIN
            return GazeSignal(
                ts_mono=ts_mono,
                direction=GazeDirection.UNCERTAIN,
                raw_direction=GazeDirection.UNCERTAIN,
                yaw_deg=self._smooth_yaw,
                pitch_deg=self._smooth_pitch,
                roll_deg=self._smooth_roll,
                yaw_rel_deg=None,
                pitch_rel_deg=None,
                horizontal_gaze_offset=None,
                vertical_gaze_offset=None,
                eye_openness_ear=None,
                eyes_likely_closed=False,
                away_duration_s=0.0,
                looking_away_confirmed=False,
                calibrated=self._cal.calibrated,
                confidence_note=f"Frame quality degraded ({frame_quality.value})",
            )

        if head_pose is None:
            self._current_dir = GazeDirection.UNCERTAIN
            return GazeSignal(
                ts_mono=ts_mono,
                direction=GazeDirection.UNCERTAIN,
                raw_direction=GazeDirection.UNCERTAIN,
                yaw_deg=self._smooth_yaw,
                pitch_deg=self._smooth_pitch,
                roll_deg=self._smooth_roll,
                yaw_rel_deg=None,
                pitch_rel_deg=None,
                horizontal_gaze_offset=None,
                vertical_gaze_offset=None,
                eye_openness_ear=eye_metrics.mean_ear if eye_metrics else None,
                eyes_likely_closed=False,
                away_duration_s=0.0,
                looking_away_confirmed=False,
                calibrated=self._cal.calibrated,
                confidence_note="Landmarks unavailable for this frame",
            )

        # Smooth Euler angles
        self._smooth_yaw = self._adaptive_ema(self._smooth_yaw, head_pose.yaw_deg)
        self._smooth_pitch = self._adaptive_ema(self._smooth_pitch, head_pose.pitch_deg)
        self._smooth_roll = self._adaptive_ema(self._smooth_roll, head_pose.roll_deg)

        base_yaw = self._cal.base_yaw_deg if self._cal.calibrated else 0.0
        base_pitch = self._cal.base_pitch_deg if self._cal.calibrated else 0.0
        yaw_rel = self._smooth_yaw - base_yaw
        pitch_rel = self._smooth_pitch - base_pitch

        # Eye openness / blink grace check
        ear = eye_metrics.mean_ear if eye_metrics is not None else None
        eyes_likely_closed = False
        if ear is not None and ear < self._cfg.ear_closed_threshold:
            if self._eyes_closed_since is None:
                self._eyes_closed_since = ts_mono
            if (ts_mono - self._eyes_closed_since) >= self._cfg.ear_blink_grace_s:
                eyes_likely_closed = True
        else:
            self._eyes_closed_since = None

        # Normalized iris offset refinement (secondary weighted signal only!)
        h_offset: float | None = None
        v_offset: float | None = None
        yaw_eff = yaw_rel
        pitch_eff = pitch_rel
        note = "Coarse head-pose estimate (not exact screen fixation)"

        if eye_metrics is not None and self._cfg.use_iris_refinement and not eyes_likely_closed:
            if eye_metrics.mean_iris_h_ratio is not None:
                self._smooth_iris_h = self._simple_ema(self._smooth_iris_h, eye_metrics.mean_iris_h_ratio)
                base_ih = self._cal.base_iris_h_ratio if self._cal.calibrated else 0.5
                raw_h = self._smooth_iris_h - base_ih
                h_offset = raw_h
                if abs(raw_h) > self._cfg.iris_deadzone_h:
                    # Positive iris ratio shift adds gentle directional bias in degrees
                    yaw_eff += raw_h * self._cfg.iris_weight_deg_h
            if eye_metrics.mean_iris_v_ratio is not None:
                self._smooth_iris_v = self._simple_ema(self._smooth_iris_v, eye_metrics.mean_iris_v_ratio)
                base_iv = self._cal.base_iris_v_ratio if self._cal.calibrated else 0.5
                raw_v = self._smooth_iris_v - base_iv
                v_offset = raw_v
                if abs(raw_v) > self._cfg.iris_deadzone_v:
                    # Higher y in image space = looking down (negative pitch)
                    pitch_eff -= raw_v * self._cfg.iris_weight_deg_v
            note = "Head pose + secondary iris offset (coarse estimate)"

        # Compute un-hysteretic raw label for diagnostic visibility
        raw_dir = self._classify_raw(yaw_rel, pitch_rel)

        # If eyes have remained closed past blink grace, classify UNCERTAIN (unless head strongly turned)
        if eyes_likely_closed and raw_dir == GazeDirection.LOOKING_AT_SCREEN:
            direction = GazeDirection.UNCERTAIN
            note = "Eyes closed beyond blink grace"
        else:
            direction = self._classify_with_hysteresis(yaw_eff, pitch_eff)

        self._current_dir = direction

        # Away timer accumulates strictly on directional looking-away states
        is_away = direction in (
            GazeDirection.LOOKING_LEFT,
            GazeDirection.LOOKING_RIGHT,
            GazeDirection.LOOKING_UP,
            GazeDirection.LOOKING_DOWN,
        )
        if is_away:
            if self._away_start_ts is None:
                self._away_start_ts = ts_mono
            away_duration = max(0.0, ts_mono - self._away_start_ts)
        else:
            self._away_start_ts = None
            away_duration = 0.0

        return GazeSignal(
            ts_mono=ts_mono,
            direction=direction,
            raw_direction=raw_dir,
            yaw_deg=self._smooth_yaw,
            pitch_deg=self._smooth_pitch,
            roll_deg=self._smooth_roll,
            yaw_rel_deg=yaw_rel,
            pitch_rel_deg=pitch_rel,
            horizontal_gaze_offset=h_offset,
            vertical_gaze_offset=v_offset,
            eye_openness_ear=ear,
            eyes_likely_closed=eyes_likely_closed,
            away_duration_s=away_duration,
            looking_away_confirmed=away_duration >= self._cfg.away_timeout_s,
            calibrated=self._cal.calibrated,
            confidence_note=note,
        )

    def _classify_raw(self, yaw_rel: float, pitch_rel: float) -> GazeDirection:
        if yaw_rel <= self._cfg.yaw_left_deg:
            return GazeDirection.LOOKING_LEFT
        if yaw_rel >= self._cfg.yaw_right_deg:
            return GazeDirection.LOOKING_RIGHT
        if pitch_rel <= self._cfg.pitch_down_deg:
            return GazeDirection.LOOKING_DOWN
        if pitch_rel >= self._cfg.pitch_up_deg:
            return GazeDirection.LOOKING_UP
        return GazeDirection.LOOKING_AT_SCREEN
