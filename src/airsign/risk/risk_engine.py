"""AirSign 2.0 multi-signal configurable privacy risk scoring engine.

Design & honesty guarantees:
  - The output risk index (0-100) is a *heuristic policy score*, NOT a
    calibrated statistical probability of data exposure or screen reading.
  - Correlated detection signals are grouped so they are never double-counted:
      * observer orientation only modulates an active additional-face signal
      * multiple additional faces add a bounded incremental bonus (not N× full score)
      * looking_away is suppressed whenever primary_face_missing is True
      * camera-health failures route to a degraded-camera flag instead of
        hallucinating visual threats (unless explicitly opted in)
  - Automatic LEVEL 4 emergency OS lock requires explicit user opt-in.
"""

from __future__ import annotations

import logging
import math
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any

from airsign.core.enums import (
    EmergencyAction,
    FrameQuality,
    GestureType,
    ObserverViewingLikelihood,
    ProtectionLevel,
    RiskTier,
)
from airsign.core.errors import ConfigValidationError

logger = logging.getLogger("airsign.risk.engine")

SCORE_DISCLAIMER = "Heuristic risk index (0-100) — not a calibrated probability"

_DEGRADED_QUALITIES = frozenset(
    {
        FrameQuality.DARK_OR_COVERED,
        FrameQuality.OVEREXPOSED,
        FrameQuality.FLAT_SIGNAL,
        FrameQuality.FROZEN,
    }
)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True, slots=True)
class RiskThresholds:
    """Configurable, validated risk band cutoffs (default: 0-24 / 25-49 / 50-74 / 75-100)."""

    elevated_min: float = 25.0
    high_min: float = 50.0
    critical_min: float = 75.0
    hysteresis_drop: float = 6.0

    def validate(self) -> RiskThresholds:
        if not (0.0 < self.elevated_min < self.high_min < self.critical_min <= 100.0):
            raise ConfigValidationError(
                "Risk thresholds must satisfy 0 < elevated_min < high_min < critical_min <= 100"
            )
        if not (0.0 <= self.hysteresis_drop <= 25.0):
            raise ConfigValidationError("hysteresis_drop must be within [0, 25]")
        return self

    def band_min(self, tier: RiskTier) -> float:
        if tier == RiskTier.CRITICAL:
            return self.critical_min
        if tier == RiskTier.HIGH:
            return self.high_min
        if tier == RiskTier.ELEVATED:
            return self.elevated_min
        return 0.0

    def classify(self, score: float) -> RiskTier:
        if score >= self.critical_min:
            return RiskTier.CRITICAL
        if score >= self.high_min:
            return RiskTier.HIGH
        if score >= self.elevated_min:
            return RiskTier.ELEVATED
        return RiskTier.LOW


@dataclass(frozen=True, slots=True)
class RiskWeights:
    """Configurable signal weights and correlated-group cap."""

    additional_face: float = 58.0
    extra_face_group_cap: float = 88.0   # caps (presence + multi-face + orientation)
    multiple_extra_face_bonus: float = 14.0  # per additional face beyond 1 (capped)
    observer_orientation_bonus: float = 20.0  # added ONLY when additional_face active
    primary_missing: float = 68.0
    looking_away: float = 42.0
    camera_health_risk: float = 35.0     # used ONLY if treat_camera_health_as_risk=True
    idle_risk: float = 78.0

    def validate(self) -> RiskWeights:
        for name in (
            "additional_face",
            "extra_face_group_cap",
            "multiple_extra_face_bonus",
            "observer_orientation_bonus",
            "primary_missing",
            "looking_away",
            "camera_health_risk",
            "idle_risk",
        ):
            val = getattr(self, name)
            if val < 0.0 or val > 100.0:
                raise ConfigValidationError(f"Weight '{name}' must be within [0, 100]")
        return self


@dataclass(frozen=True, slots=True)
class RiskEngineConfigV2:
    """Top-level validated configuration for RiskEngineV2."""

    thresholds: RiskThresholds = field(default_factory=RiskThresholds)
    weights: RiskWeights = field(default_factory=RiskWeights)

    # Confidence calibration floor (clamps raw confidence -> [floor, 1.0])
    min_confidence_floor: float = 0.45

    # Temporal leaky-integrator smoothing constants (seconds)
    attack_tau_s: float = 0.25
    release_tau_s: float = 1.10

    # Per-signal persistence ramp durations (seconds)
    extra_face_persist_s: float = 0.40
    primary_missing_persist_s: float = 1.20
    looking_away_persist_s: float = 1.50

    # Escalation & recovery timers
    escalation_debounce_s: float = 0.20
    recovery_countdown_s: float = 2.0
    min_shield_hold_s: float = 1.5

    # Camera health handling
    treat_camera_health_as_risk: bool = False

    # Emergency escalation (LEVEL 4)
    emergency_action: EmergencyAction = EmergencyAction.PRIVACY_SHIELD
    allow_auto_emergency_lock: bool = False
    critical_hold_before_emergency_s: float = 6.0

    # Anti-loop guard
    loop_guard_max_triggers: int = 8
    loop_guard_window_s: float = 15.0
    loop_guard_cooldown_s: float = 5.0

    def validate(self) -> RiskEngineConfigV2:
        self.thresholds.validate()
        self.weights.validate()
        if not (0.0 <= self.min_confidence_floor <= 0.95):
            raise ConfigValidationError("min_confidence_floor must be in [0.0, 0.95]")
        if self.attack_tau_s < 0.0 or self.release_tau_s < 0.0:
            raise ConfigValidationError("Time constants must be >= 0")
        if self.recovery_countdown_s < 0.0 or self.min_shield_hold_s < 0.0:
            raise ConfigValidationError("Hold/recovery timers must be >= 0")
        return self


@dataclass(frozen=True, slots=True)
class RiskSignalInputV2:
    """Normalized multi-signal observation fed into RiskEngineV2."""

    ts_mono: float
    additional_face_count: int = 0
    face_confidence: float = 0.90
    observer_likelihood: ObserverViewingLikelihood = ObserverViewingLikelihood.UNKNOWN
    observer_score: float = 0.0  # [0..1]
    primary_face_missing: bool = False
    primary_missing_duration_s: float = 0.0
    looking_away: bool = False
    looking_away_duration_s: float = 0.0
    gaze_confidence: float = 0.85
    gesture_triggered: bool = False
    gesture_type: GestureType = GestureType.NONE
    camera_connected: bool = True
    frame_quality: FrameQuality = FrameQuality.OK
    environment_obstructed: bool = False
    environment_frozen: bool = False
    idle_triggered: bool = False
    policy_multiplier: float = 1.0
    app_excluded: bool = False
    level_override: ProtectionLevel | None = None
    manual_panic: bool = False
    manual_lock: bool = False
    manual_recover: bool = False
    emergency_permission_granted: bool = False


@dataclass(frozen=True, slots=True)
class RiskContribution:
    """Explainable breakdown entry for a single signal group."""

    signal: str
    points: float
    confidence: float
    duration_s: float = 0.0
    note: str = ""


@dataclass(frozen=True, slots=True)
class RiskAssessmentV2:
    """Immutable decision snapshot emitted by RiskEngineV2."""

    ts_mono: float
    risk_score: float
    raw_risk_score: float
    tier: RiskTier
    protection_level: ProtectionLevel
    prev_level: ProtectionLevel
    level_changed: bool
    contributors: tuple[RiskContribution, ...]
    emergency_action: EmergencyAction | None
    is_degraded_camera: bool
    is_uncertain: bool
    manual_latch: bool
    recovery_countdown_s: float
    loop_guard_active: bool
    summary: str
    score_note: str = SCORE_DISCLAIMER


_TIER_ORDER: dict[RiskTier, int] = {
    RiskTier.LOW: 0,
    RiskTier.ELEVATED: 1,
    RiskTier.HIGH: 2,
    RiskTier.CRITICAL: 3,
}

_TIER_TO_LEVEL: dict[RiskTier, ProtectionLevel] = {
    RiskTier.LOW: ProtectionLevel.LEVEL_0_MONITORING,
    RiskTier.ELEVATED: ProtectionLevel.LEVEL_1_WARNING,
    RiskTier.HIGH: ProtectionLevel.LEVEL_2_DIMMING,
    RiskTier.CRITICAL: ProtectionLevel.LEVEL_3_PRIVACY_SHIELD,
}


class RiskEngineV2:
    """Deterministic multi-signal privacy risk scorer with hysteresis & Levels 0-4."""

    def __init__(self, config: RiskEngineConfigV2 | None = None) -> None:
        self._cfg = (config if config is not None else RiskEngineConfigV2()).validate()
        self._risk_score: float = 0.0
        self._tier: RiskTier = RiskTier.LOW
        self._level: ProtectionLevel = ProtectionLevel.LEVEL_0_MONITORING
        self._last_ts: float | None = None

        # Per-signal persistence timers
        self._extra_since: float | None = None
        self._missing_since: float | None = None
        self._away_since: float | None = None

        # State timers & latches
        self._shield_entered_ts: float | None = None
        self._critical_since_ts: float | None = None
        self._recovery_started_ts: float | None = None
        self._escalate_pending_since: float | None = None
        self._manual_latch: bool = False
        self._manual_reason: str = ""

        # Anti-loop guard
        self._activations: deque[float] = deque()
        self._loop_cooldown_until: float = 0.0

    @property
    def config(self) -> RiskEngineConfigV2:
        return self._cfg

    @property
    def risk_score(self) -> float:
        return self._risk_score

    @property
    def tier(self) -> RiskTier:
        return self._tier

    @property
    def protection_level(self) -> ProtectionLevel:
        return self._level

    @property
    def manual_latch(self) -> bool:
        return self._manual_latch

    def update_config(self, config: RiskEngineConfigV2) -> None:
        self._cfg = config.validate()

    def reset(self) -> None:
        self._risk_score = 0.0
        self._tier = RiskTier.LOW
        self._level = ProtectionLevel.LEVEL_0_MONITORING
        self._last_ts = None
        self._clear_timers()
        self._shield_entered_ts = None
        self._critical_since_ts = None
        self._manual_latch = False
        self._manual_reason = ""
        self._activations.clear()
        self._loop_cooldown_until = 0.0

    def _clear_timers(self) -> None:
        self._extra_since = None
        self._missing_since = None
        self._away_since = None
        self._recovery_started_ts = None
        self._escalate_pending_since = None

    def _calibrate_confidence(self, raw_conf: float) -> float:
        c = _clamp(raw_conf, 0.0, 1.0)
        floor = self._cfg.min_confidence_floor
        return floor + (1.0 - floor) * c

    def _smooth(self, raw: float, dt: float) -> float:
        tau = self._cfg.attack_tau_s if raw >= self._risk_score else self._cfg.release_tau_s
        if tau <= 1e-4 or dt <= 0.0:
            return _clamp(raw, 0.0, 100.0)
        alpha = 1.0 - math.exp(-dt / tau)
        return _clamp(self._risk_score + alpha * (raw - self._risk_score), 0.0, 100.0)

    def _record_activation(self, ts: float) -> bool:
        cutoff = ts - self._cfg.loop_guard_window_s
        while self._activations and self._activations[0] < cutoff:
            self._activations.popleft()
        self._activations.append(ts)
        if len(self._activations) >= self._cfg.loop_guard_max_triggers:
            self._loop_cooldown_until = ts + self._cfg.loop_guard_cooldown_s
            logger.warning("RiskEngineV2 loop guard active for %.1fs", self._cfg.loop_guard_cooldown_s)
            return False
        return True

    def _apply_hysteresis_tier(self, score: float) -> RiskTier:
        candidate = self._cfg.thresholds.classify(score)
        if _TIER_ORDER[candidate] >= _TIER_ORDER[self._tier]:
            return candidate
        # Require dropping strictly below (current_band_min - hysteresis_drop)
        hyst = self._cfg.thresholds.hysteresis_drop
        cur_min = self._cfg.thresholds.band_min(self._tier)
        if score <= max(0.0, cur_min - hyst):
            return candidate
        return self._tier

    def _compute_contributions(
        self,
        sig: RiskSignalInputV2,
        ts: float,
        degraded_camera: bool,
    ) -> tuple[float, list[RiskContribution]]:
        w = self._cfg.weights
        contribs: list[RiskContribution] = []
        raw_total = 0.0

        # Group 1: Additional face + multiple faces + observer orientation (NO double-counting!)
        if not degraded_camera and sig.additional_face_count > 0:
            self._extra_since = self._extra_since if self._extra_since is not None else ts
            dur = max(0.0, ts - self._extra_since)
            ramp = 1.0 if dur >= self._cfg.extra_face_persist_s else (
                0.5 + 0.5 * dur / max(self._cfg.extra_face_persist_s, 1e-4)
            )
            conf_w = self._calibrate_confidence(sig.face_confidence)
            base_pts = w.additional_face * ramp * conf_w

            # Incremental bonus for 2+ additional faces (bounded)
            extra_beyond_one = max(0, sig.additional_face_count - 1)
            multi_pts = min(3, extra_beyond_one) * w.multiple_extra_face_bonus * conf_w

            # Observer orientation ONLY modulates an active additional face signal
            orient_pts = 0.0
            if sig.observer_score > 0.0 or sig.observer_likelihood in (
                ObserverViewingLikelihood.MODERATE,
                ObserverViewingLikelihood.ELEVATED,
            ):
                orient_factor = _clamp(sig.observer_score, 0.0, 1.0)
                if sig.observer_likelihood == ObserverViewingLikelihood.ELEVATED:
                    orient_factor = max(orient_factor, 0.85)
                elif sig.observer_likelihood == ObserverViewingLikelihood.MODERATE:
                    orient_factor = max(orient_factor, 0.50)
                orient_pts = w.observer_orientation_bonus * orient_factor * conf_w

            group_pts = min(w.extra_face_group_cap, base_pts + multi_pts + orient_pts)
            raw_total += group_pts
            contribs.append(
                RiskContribution(
                    signal="additional_face_group",
                    points=round(group_pts, 1),
                    confidence=round(conf_w, 3),
                    duration_s=round(dur, 2),
                    note=(
                        f"{sig.additional_face_count} extra face(s), "
                        f"orient={sig.observer_likelihood.value} (grouped cap {w.extra_face_group_cap:.0f})"
                    ),
                )
            )
        else:
            self._extra_since = None

        # Group 2: Primary face missing
        if not degraded_camera and sig.primary_face_missing:
            self._missing_since = self._missing_since if self._missing_since is not None else ts
            dur = max(sig.primary_missing_duration_s, ts - self._missing_since)
            ramp = 1.0 if dur >= self._cfg.primary_missing_persist_s else (
                0.35 + 0.65 * dur / max(self._cfg.primary_missing_persist_s, 1e-4)
            )
            pts = w.primary_missing * ramp
            raw_total += pts
            contribs.append(
                RiskContribution(
                    signal="primary_missing",
                    points=round(pts, 1),
                    confidence=1.0,
                    duration_s=round(dur, 2),
                    note="Primary face not visible",
                )
            )
        else:
            self._missing_since = None

        # Group 3: Looking away (SUPPRESSED when primary_face_missing to avoid double-counting!)
        if not degraded_camera and sig.looking_away and not sig.primary_face_missing:
            self._away_since = self._away_since if self._away_since is not None else ts
            dur = max(sig.looking_away_duration_s, ts - self._away_since)
            ramp = 1.0 if dur >= self._cfg.looking_away_persist_s else (
                0.30 + 0.70 * dur / max(self._cfg.looking_away_persist_s, 1e-4)
            )
            conf_w = self._calibrate_confidence(sig.gaze_confidence)
            pts = w.looking_away * ramp * conf_w
            raw_total += pts
            contribs.append(
                RiskContribution(
                    signal="looking_away",
                    points=round(pts, 1),
                    confidence=round(conf_w, 3),
                    duration_s=round(dur, 2),
                    note="Coarse head/gaze away estimate",
                )
            )
        else:
            self._away_since = None

        # Group 4: Degraded camera health (explicit opt-in only)
        if degraded_camera and self._cfg.treat_camera_health_as_risk:
            pts = w.camera_health_risk
            raw_total += pts
            contribs.append(
                RiskContribution(
                    signal="camera_health",
                    points=round(pts, 1),
                    confidence=1.0,
                    note=f"Degraded camera ({sig.frame_quality.value})",
                )
            )

        # Group 5: Idle timeout
        if sig.idle_triggered:
            pts = w.idle_risk
            raw_total += pts
            contribs.append(
                RiskContribution(
                    signal="idle_timeout",
                    points=round(pts, 1),
                    confidence=1.0,
                    note="User inactivity threshold reached",
                )
            )

        scaled = _clamp(raw_total * _clamp(sig.policy_multiplier, 0.0, 2.5), 0.0, 100.0)
        return scaled, contribs

    def _build_assessment(
        self,
        ts: float,
        raw_score: float,
        prev_level: ProtectionLevel,
        contributors: tuple[RiskContribution, ...],
        *,
        degraded_camera: bool,
        uncertain: bool,
        emergency_action: EmergencyAction | None = None,
        recovery_countdown_s: float = 0.0,
        summary: str = "",
    ) -> RiskAssessmentV2:
        return RiskAssessmentV2(
            ts_mono=ts,
            risk_score=round(self._risk_score, 1),
            raw_risk_score=round(raw_score, 1),
            tier=self._tier,
            protection_level=self._level,
            prev_level=prev_level,
            level_changed=(prev_level != self._level),
            contributors=contributors,
            emergency_action=emergency_action,
            is_degraded_camera=degraded_camera,
            is_uncertain=uncertain,
            manual_latch=self._manual_latch,
            recovery_countdown_s=round(max(0.0, recovery_countdown_s), 2),
            loop_guard_active=(ts < self._loop_cooldown_until),
            summary=summary,
        )

    def evaluate(self, sig: RiskSignalInputV2) -> RiskAssessmentV2:
        ts = sig.ts_mono
        dt = 0.1 if self._last_ts is None else max(0.0, min(2.0, ts - self._last_ts))
        self._last_ts = ts
        prev_level = self._level

        degraded_camera = (
            not sig.camera_connected
            or sig.environment_obstructed
            or sig.environment_frozen
            or sig.frame_quality in _DEGRADED_QUALITIES
        )

        # 1. Explicit manual lock (always highest priority)
        if sig.manual_lock:
            self._manual_latch = True
            self._manual_reason = "Manual emergency lock"
            self._risk_score = 100.0
            self._tier = RiskTier.CRITICAL
            self._level = ProtectionLevel.LEVEL_4_EMERGENCY
            self._shield_entered_ts = ts
            self._recovery_started_ts = None
            return self._build_assessment(
                ts,
                100.0,
                prev_level,
                (RiskContribution("manual_lock", 100.0, 1.0, note="User requested lock"),),
                degraded_camera=degraded_camera,
                uncertain=False,
                emergency_action=EmergencyAction.LOCK_WORKSTATION,
                summary="Emergency workstation lock requested manually",
            )

        # 2. Explicit manual recovery (always clears latches)
        if sig.manual_recover:
            self._manual_latch = False
            self._manual_reason = ""
            self._risk_score = 0.0
            self._tier = RiskTier.LOW
            self._level = ProtectionLevel.LEVEL_0_MONITORING
            self._shield_entered_ts = None
            self._critical_since_ts = None
            self._clear_timers()
            return self._build_assessment(
                ts,
                0.0,
                prev_level,
                (),
                degraded_camera=degraded_camera,
                uncertain=degraded_camera,
                summary="Manual recovery completed",
            )

        # 3. Manual panic button
        if sig.manual_panic:
            self._manual_latch = True
            self._manual_reason = "Manual privacy shield"
            self._risk_score = 100.0
            self._tier = RiskTier.CRITICAL
            self._level = ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
            self._shield_entered_ts = ts
            self._recovery_started_ts = None
            return self._build_assessment(
                ts,
                100.0,
                prev_level,
                (RiskContribution("manual_panic", 100.0, 1.0, note="Manual shield activated"),),
                degraded_camera=degraded_camera,
                uncertain=False,
                summary="Privacy Shield activated manually",
            )

        # 4. Excluded app suspends automatic visual threats only (never clears manual latch)
        if sig.app_excluded and not self._manual_latch:
            self._risk_score = self._smooth(0.0, dt)
            self._tier = RiskTier.LOW
            self._level = ProtectionLevel.LEVEL_0_MONITORING
            self._clear_timers()
            return self._build_assessment(
                ts,
                0.0,
                prev_level,
                (),
                degraded_camera=degraded_camera,
                uncertain=False,
                summary="Monitoring relaxed for excluded application",
            )

        # 5. Instant gesture trigger (when allowed by loop guard)
        loop_active = ts < self._loop_cooldown_until
        if (
            sig.gesture_triggered
            and sig.gesture_type in (GestureType.OPEN_PALM, GestureType.CLOSED_FIST)
            and not loop_active
            and self._record_activation(ts)
        ):
            self._manual_latch = True
            self._manual_reason = f"Gesture {sig.gesture_type.value}"
            self._risk_score = 100.0
            self._tier = RiskTier.CRITICAL
            self._level = ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
            self._shield_entered_ts = ts
            self._recovery_started_ts = None
            return self._build_assessment(
                ts,
                100.0,
                prev_level,
                (RiskContribution("gesture_override", 100.0, 1.0, note=sig.gesture_type.value),),
                degraded_camera=degraded_camera,
                uncertain=False,
                summary=f"Privacy Shield activated via {sig.gesture_type.value}",
            )

        # 6. Hold manual latch cleanly until explicit recovery
        if self._manual_latch:
            return self._build_assessment(
                ts,
                100.0,
                prev_level,
                (RiskContribution("manual_latch", 100.0, 1.0, note=self._manual_reason),),
                degraded_camera=degraded_camera,
                uncertain=False,
                summary=self._manual_reason or "Manual shield latched",
            )

        # 7. Compute grouped, non-double-counted risk score + smooth temporally
        raw_score, contribs = self._compute_contributions(sig, ts, degraded_camera)
        self._risk_score = self._smooth(raw_score, dt)

        hyst_tier = self._apply_hysteresis_tier(self._risk_score)
        target_level = _TIER_TO_LEVEL[hyst_tier]

        # Optional App Guard level override (never downgrades below computed threat when higher)
        if sig.level_override is not None and sig.level_override.numeric > target_level.numeric:
            target_level = sig.level_override

        # Track CRITICAL persistence for optional LEVEL 4 emergency action
        if hyst_tier == RiskTier.CRITICAL:
            self._critical_since_ts = self._critical_since_ts if self._critical_since_ts is not None else ts
        else:
            self._critical_since_ts = None

        emergency_action: EmergencyAction | None = None
        can_emergency = (
            self._cfg.emergency_action == EmergencyAction.LOCK_WORKSTATION
            and self._cfg.allow_auto_emergency_lock
            and sig.emergency_permission_granted
        )
        if (
            self._critical_since_ts is not None
            and (ts - self._critical_since_ts) >= self._cfg.critical_hold_before_emergency_s
            and can_emergency
        ):
            target_level = ProtectionLevel.LEVEL_4_EMERGENCY
            emergency_action = EmergencyAction.LOCK_WORKSTATION

        # 8. Escalation debounce & recovery countdown hysteresis
        countdown_rem = 0.0
        if target_level.numeric > self._level.numeric:
            self._recovery_started_ts = None
            if loop_active:
                pass  # loop guard holds current level temporarily
            else:
                self._escalate_pending_since = (
                    self._escalate_pending_since if self._escalate_pending_since is not None else ts
                )
                if (ts - self._escalate_pending_since) >= self._cfg.escalation_debounce_s:
                    if target_level.numeric >= ProtectionLevel.LEVEL_3_PRIVACY_SHIELD.numeric:
                        self._record_activation(ts)
                        self._shield_entered_ts = ts
                    self._tier = hyst_tier
                    self._level = target_level
                    self._escalate_pending_since = None
        elif target_level.numeric < self._level.numeric:
            self._escalate_pending_since = None
            hold_ok = True
            if self._level.numeric >= ProtectionLevel.LEVEL_3_PRIVACY_SHIELD.numeric and self._shield_entered_ts is not None:
                hold_ok = (ts - self._shield_entered_ts) >= self._cfg.min_shield_hold_s
            if not hold_ok:
                countdown_rem = self._cfg.recovery_countdown_s
            else:
                if self._recovery_started_ts is None:
                    self._recovery_started_ts = ts
                elapsed_rec = max(0.0, ts - self._recovery_started_ts)
                countdown_rem = max(0.0, self._cfg.recovery_countdown_s - elapsed_rec)
                if elapsed_rec >= self._cfg.recovery_countdown_s:
                    self._tier = hyst_tier
                    self._level = target_level
                    self._recovery_started_ts = None
                    if target_level.numeric < ProtectionLevel.LEVEL_3_PRIVACY_SHIELD.numeric:
                        self._shield_entered_ts = None
        else:
            self._escalate_pending_since = None
            self._recovery_started_ts = None
            self._tier = hyst_tier

        if degraded_camera and not contribs:
            summary = f"Degraded camera state ({sig.frame_quality.value}) — visual threats paused"
        elif contribs:
            summary = f"{self._tier.value} ({self._risk_score:.0f}) — " + ", ".join(c.signal for c in contribs)
        else:
            summary = "Monitoring — no active privacy signals"

        return self._build_assessment(
            ts,
            raw_score,
            prev_level,
            tuple(contribs),
            degraded_camera=degraded_camera,
            uncertain=degraded_camera,
            emergency_action=emergency_action,
            recovery_countdown_s=countdown_rem,
            summary=summary,
        )

    def export_state(self) -> dict[str, Any]:
        """Export lightweight numeric state for restart recovery (never latches stale shield)."""
        return {
            "risk_score": round(self._risk_score, 1),
            "tier": self._tier.value,
            "thresholds": asdict(self._cfg.thresholds),
            "weights": asdict(self._cfg.weights),
            "emergency_action": self._cfg.emergency_action.value,
            "allow_auto_emergency_lock": self._cfg.allow_auto_emergency_lock,
        }

    def restore_state(self, data: dict[str, Any]) -> None:
        """Restore validated configuration safely without trapping user on startup."""
        if "thresholds" in data:
            t = data["thresholds"]
            new_t = RiskThresholds(**t).validate()
            self._cfg = RiskEngineConfigV2(
                **{**asdict(self._cfg), "thresholds": new_t, "weights": self._cfg.weights}
            )
        if "weights" in data:
            w = data["weights"]
            new_w = RiskWeights(**w).validate()
            self._cfg = RiskEngineConfigV2(
                **{**asdict(self._cfg), "thresholds": self._cfg.thresholds, "weights": new_w}
            )
        # Never restore an active manual latch across process restarts
        self._manual_latch = False
        self._level = ProtectionLevel.LEVEL_0_MONITORING
        self._tier = RiskTier.LOW
        self._risk_score = 0.0
