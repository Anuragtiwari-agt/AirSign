"""Event-driven Privacy Risk Engine & deterministic Finite State Machine.

States (Phase 3 specification):
  IDLE              -> Engine initialized, monitoring not armed
  MONITORING        -> Actively scoring incoming privacy signals
  SUSPICIOUS        -> Elevated risk or persisted warning (soft dim / warning)
  PROTECTION_ACTIVE -> Active threat or manual trigger (overlay / dim / optional lock)
  RECOVERY_PENDING  -> Threat cleared; waiting for min-hold & recovery hold timers
  PAUSED            -> Temporarily paused by user or excluded-app policy
  ERROR             -> Camera disconnect or subsystem error (manual recovery still works!)

Safety invariants:
  1. Invalid transitions are rejected by VALID_TRANSITIONS.
  2. Manual hotkey / button triggers set manual_latch=True and NEVER auto-recover.
  3. Automatic Windows OS locking requires explicit allow_auto_os_lock=True.
  4. Anti-loop guard prevents infinite rapid activation/recovery flapping.
"""

from __future__ import annotations

import logging
import math
from collections import deque
from collections.abc import Callable

from airsign.core.enums import (
    AppPolicyDecision,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)
from airsign.core.protection_types import (
    PrivacyEngineConfig,
    PrivacySignalInput,
    ProtectionDecision,
    ProtectionTransition,
)

logger = logging.getLogger("airsign.privacy.engine")

VALID_TRANSITIONS: dict[ProtectionState, frozenset[ProtectionState]] = {
    ProtectionState.IDLE: frozenset({
        ProtectionState.MONITORING,
        ProtectionState.PROTECTION_ACTIVE,
        ProtectionState.PAUSED,
        ProtectionState.ERROR,
    }),
    ProtectionState.MONITORING: frozenset({
        ProtectionState.IDLE,
        ProtectionState.SUSPICIOUS,
        ProtectionState.PROTECTION_ACTIVE,
        ProtectionState.PAUSED,
        ProtectionState.ERROR,
    }),
    ProtectionState.SUSPICIOUS: frozenset({
        ProtectionState.IDLE,
        ProtectionState.MONITORING,
        ProtectionState.PROTECTION_ACTIVE,
        ProtectionState.PAUSED,
        ProtectionState.ERROR,
    }),
    ProtectionState.PROTECTION_ACTIVE: frozenset({
        ProtectionState.IDLE,
        ProtectionState.RECOVERY_PENDING,
        ProtectionState.MONITORING,  # explicit manual recovery hotkey/button
        ProtectionState.PAUSED,
        ProtectionState.ERROR,
    }),
    ProtectionState.RECOVERY_PENDING: frozenset({
        ProtectionState.IDLE,
        ProtectionState.MONITORING,
        ProtectionState.SUSPICIOUS,
        ProtectionState.PROTECTION_ACTIVE,
        ProtectionState.PAUSED,
        ProtectionState.ERROR,
    }),
    ProtectionState.PAUSED: frozenset({
        ProtectionState.IDLE,
        ProtectionState.MONITORING,
        ProtectionState.PROTECTION_ACTIVE,  # manual panic still works while paused
        ProtectionState.ERROR,
    }),
    ProtectionState.ERROR: frozenset({
        ProtectionState.IDLE,
        ProtectionState.MONITORING,
        ProtectionState.PROTECTION_ACTIVE,  # manual panic still works even without camera
        ProtectionState.PAUSED,
    }),
}

_WARNING_MESSAGES: dict[ThreatReason, str] = {
    ThreatReason.EXTRA_FACE: "Additional person detected behind you",
    ThreatReason.PRIMARY_MISSING: "Primary user not visible",
    ThreatReason.LOOKING_AWAY: "Attention turned away from screen",
    ThreatReason.PALM_GESTURE: "Palm privacy gesture activated",
    ThreatReason.MANUAL_HOTKEY: "Manual privacy shield activated",
    ThreatReason.MANUAL_BUTTON: "Privacy shield activated manually",
    ThreatReason.CAMERA_DISCONNECTED: "Webcam disconnected or unavailable",
    ThreatReason.SYSTEM_ERROR: "Monitoring subsystem error",
    ThreatReason.EXCLUDED_APP: "Paused for excluded application",
    ThreatReason.NONE: "",
}


class PrivacyEngine:
    """Pure, deterministic, clock-injected privacy risk scoring and FSM engine."""

    def __init__(
        self,
        config: PrivacyEngineConfig | None = None,
        *,
        on_transition: Callable[[ProtectionTransition], None] | None = None,
    ) -> None:
        self._cfg = config if config is not None else PrivacyEngineConfig()
        self._on_transition = on_transition

        self._state: ProtectionState = ProtectionState.IDLE
        self._risk_score: float = 0.0
        self._last_ts: float | None = None

        # Per-signal persistence timers
        self._extra_since: float | None = None
        self._missing_since: float | None = None
        self._away_since: float | None = None
        self._suspicious_since: float | None = None

        # Protection state timers & latches
        self._protection_entered_ts: float | None = None
        self._recovery_started_ts: float | None = None
        self._manual_latch: bool = False
        self._active_reason: ThreatReason = ThreatReason.NONE
        self._error_message: str | None = None

        # Anti-infinite-loop guard
        self._recent_activations: deque[float] = deque()
        self._loop_cooldown_until: float = 0.0

        # Auto OS lock cooldown
        self._last_lock_ts: float = -1e9

        # Transition audit ring buffer (useful for UI & diagnostics)
        self._history: deque[ProtectionTransition] = deque(maxlen=200)

    @property
    def state(self) -> ProtectionState:
        return self._state

    @property
    def risk_score(self) -> float:
        return self._risk_score

    @property
    def manual_latch(self) -> bool:
        return self._manual_latch

    @property
    def transition_history(self) -> tuple[ProtectionTransition, ...]:
        return tuple(self._history)

    def update_config(self, config: PrivacyEngineConfig) -> None:
        self._cfg = config

    def _transition(self, target: ProtectionState, ts: float, reason: ThreatReason, detail: str = "") -> bool:
        if target == self._state:
            return False
        allowed = VALID_TRANSITIONS[self._state]
        if target not in allowed:
            logger.error("Blocked illegal FSM transition %s -> %s (reason=%s)", self._state.value, target.value, reason.value)
            return False

        prev = self._state
        self._state = target
        evt = ProtectionTransition(
            ts_mono=ts,
            prev_state=prev,
            new_state=target,
            reason=reason,
            risk_score=round(self._risk_score, 1),
            detail=detail,
        )
        self._history.append(evt)
        logger.info("FSM %s -> %s | reason=%s risk=%.1f %s", prev.value, target.value, reason.value, self._risk_score, detail)
        if self._on_transition is not None:
            try:
                self._on_transition(evt)
            except Exception as exc:
                logger.debug("Transition callback error: %s", exc)
        return True

    def start(self, ts_mono: float) -> ProtectionDecision:
        """Arm the engine (IDLE/PAUSED/ERROR -> MONITORING)."""
        self._error_message = None
        self._last_ts = ts_mono
        self._transition(ProtectionState.MONITORING, ts_mono, ThreatReason.NONE, "armed")
        return self._snapshot(ts_mono, self._state, True, 0.0, ())

    def pause(self, ts_mono: float, reason: ThreatReason = ThreatReason.NONE) -> ProtectionDecision:
        """Pause automatic monitoring without disabling emergency manual protection."""
        prev = self._state
        if not self._manual_latch:
            self._clear_timers()
            self._risk_score = 0.0
            self._active_reason = reason
            self._transition(ProtectionState.PAUSED, ts_mono, reason, "paused")
        return self._snapshot(ts_mono, prev, prev != self._state, 0.0, ())

    def resume(self, ts_mono: float) -> ProtectionDecision:
        prev = self._state
        if self._state in (ProtectionState.PAUSED, ProtectionState.IDLE, ProtectionState.ERROR):
            self._error_message = None
            self._clear_timers()
            self._transition(ProtectionState.MONITORING, ts_mono, ThreatReason.NONE, "resumed")
        return self._snapshot(ts_mono, prev, prev != self._state, 0.0, ())

    def stop(self, ts_mono: float) -> ProtectionDecision:
        """Disarm & clear latches safely during shutdown."""
        prev = self._state
        self._manual_latch = False
        self._active_reason = ThreatReason.NONE
        self._error_message = None
        self._risk_score = 0.0
        self._clear_timers()
        self._transition(ProtectionState.IDLE, ts_mono, ThreatReason.NONE, "stopped")
        return self._snapshot(ts_mono, prev, prev != self._state, 0.0, ())

    def _clear_timers(self) -> None:
        self._extra_since = None
        self._missing_since = None
        self._away_since = None
        self._suspicious_since = None
        self._recovery_started_ts = None

    def _record_activation(self, ts_mono: float) -> bool:
        """Return False if loop guard trips due to excessive rapid activations."""
        cutoff = ts_mono - self._cfg.loop_guard_window_s
        while self._recent_activations and self._recent_activations[0] < cutoff:
            self._recent_activations.popleft()
        self._recent_activations.append(ts_mono)
        if len(self._recent_activations) >= self._cfg.loop_guard_max_triggers:
            self._loop_cooldown_until = ts_mono + self._cfg.loop_guard_cooldown_s
            logger.warning(
                "Anti-loop guard engaged for %.1fs after %d rapid activations",
                self._cfg.loop_guard_cooldown_s,
                len(self._recent_activations),
            )
            return False
        return True

    def _smooth_risk(self, raw: float, dt: float) -> float:
        tau = self._cfg.attack_tau_s if raw >= self._risk_score else self._cfg.release_tau_s
        if tau <= 1e-4 or dt <= 0.0:
            return raw
        alpha = 1.0 - math.exp(-dt / tau)
        return max(0.0, min(100.0, self._risk_score + alpha * (raw - self._risk_score)))

    def _action_for_reason(self, reason: ThreatReason) -> ProtectionAction:
        mapping = {
            ThreatReason.EXTRA_FACE: self._cfg.action_extra_face,
            ThreatReason.PRIMARY_MISSING: self._cfg.action_primary_missing,
            ThreatReason.LOOKING_AWAY: self._cfg.action_looking_away,
            ThreatReason.PALM_GESTURE: self._cfg.action_palm_gesture,
            ThreatReason.MANUAL_HOTKEY: self._cfg.action_manual_protect,
            ThreatReason.MANUAL_BUTTON: self._cfg.action_manual_protect,
        }
        return mapping.get(reason, ProtectionAction.OVERLAY)

    def _should_auto_lock(self, ts_mono: float) -> bool:
        if not self._cfg.allow_auto_os_lock:
            return False
        if self._protection_entered_ts is None:
            return False
        if (ts_mono - self._last_lock_ts) < self._cfg.lock_cooldown_s:
            return False
        if (ts_mono - self._protection_entered_ts) < self._cfg.auto_lock_after_s:
            return False
        return not self._manual_latch  # manual overlay stays overlay unless manual lock pressed

    def _snapshot(
        self,
        ts_mono: float,
        prev_state: ProtectionState,
        transitioned: bool,
        raw_risk: float,
        active_reasons: tuple[ThreatReason, ...],
        *,
        override_action: ProtectionAction | None = None,
    ) -> ProtectionDecision:
        loop_active = ts_mono < self._loop_cooldown_until
        if override_action is not None:
            action = override_action
            opacity = 0.0
            click_through = True
        elif self._state == ProtectionState.PROTECTION_ACTIVE:
            action = self._action_for_reason(self._active_reason)
            if action == ProtectionAction.LOCK_OS and not self._cfg.allow_auto_os_lock and not self._manual_latch:
                # Safety gate: downgrade unauthorized auto lock to safe overlay
                action = ProtectionAction.OVERLAY
            opacity = 0.78 if action == ProtectionAction.DIM else 0.0
            click_through = False
        elif self._state == ProtectionState.RECOVERY_PENDING:
            action = self._action_for_reason(self._active_reason)
            if action == ProtectionAction.LOCK_OS:
                action = ProtectionAction.OVERLAY
            opacity = 0.55 if action == ProtectionAction.DIM else 0.0
            click_through = False
        elif self._state == ProtectionState.SUSPICIOUS:
            action = self._cfg.action_suspicious
            opacity = 0.45 if action == ProtectionAction.DIM else 0.0
            click_through = True
        else:
            action = ProtectionAction.NONE
            opacity = 0.0
            click_through = True

        return ProtectionDecision(
            ts_mono=ts_mono,
            state=self._state,
            prev_state=prev_state,
            transitioned=transitioned,
            risk_score=round(self._risk_score, 1),
            raw_risk_score=round(raw_risk, 1),
            action=action,
            reason=self._active_reason,
            manual_latch=self._manual_latch,
            warning_message=_WARNING_MESSAGES.get(self._active_reason, ""),
            dim_opacity=opacity,
            click_through=click_through,
            error_message=self._error_message,
            loop_guard_active=loop_active,
            active_reasons=active_reasons,
        )

    def process(self, sig: PrivacySignalInput) -> ProtectionDecision:
        """Process a single signal snapshot and return the resulting ProtectionDecision."""
        ts = sig.ts_mono
        dt = 0.1 if self._last_ts is None else max(0.0, min(2.0, ts - self._last_ts))
        self._last_ts = ts
        prev_state = self._state

        # --- 1. Explicit Manual Lock (ALWAYS works, highest priority) ---
        if sig.manual_lock_requested:
            self._last_lock_ts = ts
            self._active_reason = ThreatReason.MANUAL_HOTKEY
            self._manual_latch = True
            self._protection_entered_ts = ts
            self._transition(ProtectionState.PROTECTION_ACTIVE, ts, ThreatReason.MANUAL_HOTKEY, "manual_lock")
            return self._snapshot(
                ts,
                prev_state,
                prev_state != self._state,
                100.0,
                (ThreatReason.MANUAL_HOTKEY,),
                override_action=ProtectionAction.LOCK_OS,
            )

        # --- 2. Explicit Recovery / Dismiss Request ---
        if sig.recovery_requested and self._state in (
            ProtectionState.PROTECTION_ACTIVE,
            ProtectionState.RECOVERY_PENDING,
            ProtectionState.SUSPICIOUS,
            ProtectionState.ERROR,
        ):
            self._manual_latch = False
            self._active_reason = ThreatReason.NONE
            self._error_message = None
            self._risk_score = 0.0
            self._clear_timers()
            target = ProtectionState.MONITORING if sig.camera_connected else ProtectionState.ERROR
            self._transition(target, ts, ThreatReason.NONE, "manual_recovery")
            return self._snapshot(ts, prev_state, prev_state != self._state, 0.0, ())

        # --- 3. Instant Manual Protect (Hotkey / Button) ---
        if sig.manual_hotkey_triggered or sig.manual_button_triggered:
            reason = ThreatReason.MANUAL_HOTKEY if sig.manual_hotkey_triggered else ThreatReason.MANUAL_BUTTON
            self._manual_latch = True
            self._active_reason = reason
            self._risk_score = 100.0
            self._protection_entered_ts = ts
            self._recovery_started_ts = None
            self._transition(ProtectionState.PROTECTION_ACTIVE, ts, reason, "manual_latch")
            return self._snapshot(ts, prev_state, prev_state != self._state, 100.0, (reason,))

        # --- 4. System Error / Camera Disconnection ---
        if sig.error_message:
            self._error_message = sig.error_message
            if not (self._manual_latch and self._state == ProtectionState.PROTECTION_ACTIVE):
                self._active_reason = ThreatReason.SYSTEM_ERROR
                self._transition(ProtectionState.ERROR, ts, ThreatReason.SYSTEM_ERROR, sig.error_message)
            return self._snapshot(ts, prev_state, prev_state != self._state, self._risk_score, (ThreatReason.SYSTEM_ERROR,))

        if not sig.camera_connected and self._cfg.camera_error_triggers_error_state:
            self._error_message = "Camera disconnected"
            if self._manual_latch and self._cfg.keep_manual_protection_on_camera_loss and self._state == ProtectionState.PROTECTION_ACTIVE:
                return self._snapshot(ts, prev_state, False, self._risk_score, (self._active_reason,))
            if self._state != ProtectionState.IDLE and self._state != ProtectionState.PAUSED:
                self._active_reason = ThreatReason.CAMERA_DISCONNECTED
                self._transition(ProtectionState.ERROR, ts, ThreatReason.CAMERA_DISCONNECTED, "camera_lost")
            return self._snapshot(ts, prev_state, prev_state != self._state, 0.0, (ThreatReason.CAMERA_DISCONNECTED,))

        # Recover automatically from ERROR once camera reconnects
        if self._state == ProtectionState.ERROR and sig.camera_connected and not sig.error_message:
            self._error_message = None
            self._active_reason = ThreatReason.NONE
            self._transition(ProtectionState.MONITORING, ts, ThreatReason.NONE, "camera_recovered")

        # --- 5. IDLE or PAUSED (skip automatic visual scoring) ---
        if self._state in (ProtectionState.IDLE, ProtectionState.PAUSED):
            return self._snapshot(ts, prev_state, prev_state != self._state, 0.0, ())

        # --- 6. App Policy Exclusion (suspends automatic visual threats only) ---
        if sig.app_policy_decision in (AppPolicyDecision.EXCLUDED, AppPolicyDecision.OUT_OF_SCOPE):
            if not self._manual_latch:
                self._risk_score = self._smooth_risk(0.0, dt)
                self._clear_timers()
                if self._state in (ProtectionState.SUSPICIOUS, ProtectionState.PROTECTION_ACTIVE, ProtectionState.RECOVERY_PENDING):
                    self._active_reason = ThreatReason.EXCLUDED_APP
                    self._transition(ProtectionState.MONITORING, ts, ThreatReason.EXCLUDED_APP, "app_excluded")
            return self._snapshot(ts, prev_state, prev_state != self._state, 0.0, ())

        # --- 7. Instant Palm Gesture Trigger (bypasses gradual risk ramp) ---
        loop_guard_active = ts < self._loop_cooldown_until
        if sig.palm_gesture_triggered and not loop_guard_active and self._record_activation(ts):
            self._active_reason = ThreatReason.PALM_GESTURE
            self._risk_score = 100.0
            self._protection_entered_ts = ts
            self._recovery_started_ts = None
            self._transition(ProtectionState.PROTECTION_ACTIVE, ts, ThreatReason.PALM_GESTURE, "palm_instant")
            return self._snapshot(ts, prev_state, prev_state != self._state, 100.0, (ThreatReason.PALM_GESTURE,))

        # --- 8. Update Per-Signal Persistence Timers ---
        active_reasons: list[ThreatReason] = []
        raw_risk = 0.0

        if sig.extra_face_detected:
            self._extra_since = self._extra_since if self._extra_since is not None else ts
            active_reasons.append(ThreatReason.EXTRA_FACE)
            dur = ts - self._extra_since
            ramp = 1.0 if dur >= self._cfg.extra_face_persist_s else (0.5 + 0.5 * dur / max(self._cfg.extra_face_persist_s, 1e-4))
            raw_risk += self._cfg.weight_extra_face * ramp
        else:
            self._extra_since = None

        if sig.primary_face_missing:
            self._missing_since = self._missing_since if self._missing_since is not None else ts
            active_reasons.append(ThreatReason.PRIMARY_MISSING)
            dur = ts - self._missing_since
            ramp = 1.0 if dur >= self._cfg.primary_missing_persist_s else (0.35 + 0.65 * dur / max(self._cfg.primary_missing_persist_s, 1e-4))
            raw_risk += self._cfg.weight_primary_missing * ramp
        else:
            self._missing_since = None

        if sig.looking_away and not sig.primary_face_missing:
            self._away_since = self._away_since if self._away_since is not None else ts
            active_reasons.append(ThreatReason.LOOKING_AWAY)
            dur = ts - self._away_since
            ramp = 1.0 if dur >= self._cfg.looking_away_persist_s else (0.30 + 0.70 * dur / max(self._cfg.looking_away_persist_s, 1e-4))
            raw_risk += self._cfg.weight_looking_away * ramp
        else:
            self._away_since = None

        mult = self._cfg.strict_app_multiplier if sig.app_policy_decision == AppPolicyDecision.PROTECTED_STRICT else 1.0
        raw_risk = min(100.0, raw_risk * mult)
        self._risk_score = self._smooth_risk(raw_risk, dt)

        # Pick highest-priority current reason
        primary_reason = ThreatReason.NONE
        for candidate in (ThreatReason.EXTRA_FACE, ThreatReason.PRIMARY_MISSING, ThreatReason.LOOKING_AWAY):
            if candidate in active_reasons:
                primary_reason = candidate
                break

        # --- 9. State Machine Evaluation ---
        if self._state == ProtectionState.MONITORING:
            if not loop_guard_active and self._risk_score >= self._cfg.protect_threshold and primary_reason != ThreatReason.NONE:
                if self._record_activation(ts):
                    self._active_reason = primary_reason
                    self._protection_entered_ts = ts
                    self._recovery_started_ts = None
                    self._transition(ProtectionState.PROTECTION_ACTIVE, ts, primary_reason, f"risk={self._risk_score:.1f}")
            elif self._risk_score >= self._cfg.suspicious_threshold and primary_reason != ThreatReason.NONE:
                self._suspicious_since = self._suspicious_since if self._suspicious_since is not None else ts
                if (ts - self._suspicious_since) >= self._cfg.suspicious_debounce_s:
                    self._active_reason = primary_reason
                    self._transition(ProtectionState.SUSPICIOUS, ts, primary_reason, f"risk={self._risk_score:.1f}")
            else:
                self._suspicious_since = None

        elif self._state == ProtectionState.SUSPICIOUS:
            if not loop_guard_active and self._risk_score >= self._cfg.protect_threshold and primary_reason != ThreatReason.NONE:
                if self._record_activation(ts):
                    self._active_reason = primary_reason
                    self._protection_entered_ts = ts
                    self._recovery_started_ts = None
                    self._transition(ProtectionState.PROTECTION_ACTIVE, ts, primary_reason, "escalated")
            elif self._risk_score < self._cfg.recovery_score_threshold and not active_reasons:
                self._suspicious_since = None
                self._active_reason = ThreatReason.NONE
                self._transition(ProtectionState.MONITORING, ts, ThreatReason.NONE, "cleared")
            elif primary_reason != ThreatReason.NONE:
                self._active_reason = primary_reason

        elif self._state == ProtectionState.PROTECTION_ACTIVE:
            # Explicit auto-lock check (ONLY when allow_auto_os_lock=True)
            if self._should_auto_lock(ts):
                self._last_lock_ts = ts
                logger.warning("Explicit auto-lock threshold reached after %.1fs; requesting OS lock", self._cfg.auto_lock_after_s)
                return self._snapshot(
                    ts,
                    prev_state,
                    False,
                    raw_risk,
                    tuple(active_reasons),
                    override_action=ProtectionAction.LOCK_OS,
                )

            if self._manual_latch:
                # Never auto-recover a manually latched shield!
                return self._snapshot(ts, prev_state, False, raw_risk, tuple(active_reasons))

            # Optional max auto-overlay safety cap
            if (
                self._cfg.max_auto_overlay_s > 0
                and self._protection_entered_ts is not None
                and (ts - self._protection_entered_ts) >= self._cfg.max_auto_overlay_s
            ):
                self._active_reason = ThreatReason.NONE
                self._clear_timers()
                self._transition(ProtectionState.MONITORING, ts, ThreatReason.NONE, "safety_max_timeout")
                return self._snapshot(ts, prev_state, True, raw_risk, tuple(active_reasons))

            hold_elapsed = (
                self._protection_entered_ts is not None
                and (ts - self._protection_entered_ts) >= self._cfg.min_protection_hold_s
            )
            safe_now = (not active_reasons) and (self._risk_score < self._cfg.recovery_score_threshold)
            if self._cfg.auto_recover_enabled and hold_elapsed and safe_now:
                self._recovery_started_ts = ts
                self._transition(ProtectionState.RECOVERY_PENDING, ts, ThreatReason.NONE, "threat_cleared")

        elif self._state == ProtectionState.RECOVERY_PENDING:
            if not loop_guard_active and self._risk_score >= self._cfg.protect_threshold and primary_reason != ThreatReason.NONE:
                self._active_reason = primary_reason
                self._recovery_started_ts = None
                self._transition(ProtectionState.PROTECTION_ACTIVE, ts, primary_reason, "threat_returned")
            elif active_reasons:
                self._recovery_started_ts = None
            else:
                if self._recovery_started_ts is None:
                    self._recovery_started_ts = ts
                if (ts - self._recovery_started_ts) >= self._cfg.recovery_hold_s:
                    self._active_reason = ThreatReason.NONE
                    self._recovery_started_ts = None
                    self._protection_entered_ts = None
                    self._transition(ProtectionState.MONITORING, ts, ThreatReason.NONE, "recovered")

        return self._snapshot(ts, prev_state, prev_state != self._state, raw_risk, tuple(active_reasons))
