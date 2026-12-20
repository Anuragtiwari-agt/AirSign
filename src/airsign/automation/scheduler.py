"""AirSign 2.0 AutomationController — modes, scheduling, idle protection & persistence."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from airsign.automation.profiles import (
    AutomationPermissions,
    AutomationProfile,
    builtin_profiles,
)
from airsign.core.enums import AutomationMode, EmergencyAction
from airsign.core.errors import ConfigValidationError
from airsign.risk.risk_engine import RiskEngineConfigV2, RiskThresholds, RiskWeights
from airsign.windows.system_integration import get_idle_seconds

logger = logging.getLogger("airsign.automation.scheduler")


def _parse_hhmm(value: str) -> int:
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ConfigValidationError(f"Invalid time '{value}', expected HH:MM")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ConfigValidationError(f"Out-of-range time '{value}'")
    return h * 60 + m


@dataclass(frozen=True, slots=True)
class ScheduleRule:
    """Scheduled mode switch rule supporting daytime and overnight windows."""

    name: str
    mode: AutomationMode
    start_hhmm: str  # e.g. "09:00"
    end_hhmm: str    # e.g. "17:30" or overnight "22:00" -> "06:00"
    weekdays: frozenset[int] = field(default_factory=lambda: frozenset({0, 1, 2, 3, 4}))  # 0=Mon..6=Sun
    enabled: bool = True

    def validate(self) -> ScheduleRule:
        if not self.name.strip():
            raise ConfigValidationError("ScheduleRule.name cannot be empty")
        _parse_hhmm(self.start_hhmm)
        _parse_hhmm(self.end_hhmm)
        if not all(0 <= d <= 6 for d in self.weekdays):
            raise ConfigValidationError("Weekdays must be integers 0..6")
        return self

    def matches(self, now: datetime) -> bool:
        if not self.enabled:
            return False
        start_m = _parse_hhmm(self.start_hhmm)
        end_m = _parse_hhmm(self.end_hhmm)
        cur_m = now.hour * 60 + now.minute
        wd = now.weekday()

        if start_m <= end_m:
            return wd in self.weekdays and start_m <= cur_m < end_m
        # Overnight window (e.g., 22:00 -> 06:00)
        if cur_m >= start_m:
            return wd in self.weekdays
        prev_wd = (wd - 1) % 7
        return prev_wd in self.weekdays and cur_m < end_m


class AutomationController:
    """Coordinates operating modes, explicit permissions, scheduling, and idle protection."""

    def __init__(
        self,
        *,
        initial_mode: AutomationMode = AutomationMode.WORK,
        permissions: AutomationPermissions | None = None,
        idle_probe: Callable[[], float] | None = None,
    ) -> None:
        self._presets = builtin_profiles()
        self._custom_profiles: dict[str, AutomationProfile] = {}
        self._active_custom_name: str | None = None
        self._mode: AutomationMode = initial_mode if initial_mode != AutomationMode.CUSTOM else AutomationMode.WORK
        self._permissions = permissions if permissions is not None else AutomationPermissions()
        self._rules: list[ScheduleRule] = []
        self._idle_probe: Callable[[], float] = idle_probe if idle_probe is not None else get_idle_seconds

    @property
    def mode(self) -> AutomationMode:
        return self._mode

    @property
    def permissions(self) -> AutomationPermissions:
        return self._permissions

    @property
    def schedule_rules(self) -> tuple[ScheduleRule, ...]:
        return tuple(self._rules)

    def set_permissions(self, permissions: AutomationPermissions) -> None:
        self._permissions = permissions

    def set_mode(self, mode: AutomationMode, *, custom_name: str | None = None) -> AutomationProfile:
        if mode == AutomationMode.CUSTOM:
            if not custom_name or custom_name not in self._custom_profiles:
                raise ConfigValidationError(f"Unknown custom profile '{custom_name}'")
            self._mode = AutomationMode.CUSTOM
            self._active_custom_name = custom_name
            return self._custom_profiles[custom_name]
        self._mode = mode
        self._active_custom_name = None
        return self._presets[mode]

    def register_custom_profile(self, profile: AutomationProfile) -> None:
        profile.risk_config.validate()
        self._custom_profiles[profile.name] = profile

    def remove_custom_profile(self, name: str) -> bool:
        removed = self._custom_profiles.pop(name, None) is not None
        if removed and self._active_custom_name == name:
            self._mode = AutomationMode.WORK
            self._active_custom_name = None
        return removed

    def list_custom_profiles(self) -> tuple[AutomationProfile, ...]:
        return tuple(self._custom_profiles.values())

    def active_profile(self) -> AutomationProfile:
        if self._mode == AutomationMode.CUSTOM and self._active_custom_name in self._custom_profiles:
            return self._custom_profiles[self._active_custom_name]
        return self._presets.get(self._mode, self._presets[AutomationMode.WORK])

    def set_schedule_rules(self, rules: list[ScheduleRule] | tuple[ScheduleRule, ...]) -> None:
        validated = [r.validate() for r in rules]
        self._rules = validated

    def evaluate_schedule(self, now: datetime | None = None) -> AutomationMode | None:
        """Return matching scheduled mode ONLY when allow_schedule_switching=True."""
        if not self._permissions.allow_schedule_switching:
            return None
        current = now if now is not None else datetime.now()
        for rule in self._rules:
            if rule.matches(current):
                return rule.mode
        return None

    def is_idle_triggered(self) -> bool:
        """Return True ONLY when allow_idle_protection=True and idle exceeds profile timeout."""
        if not self._permissions.allow_idle_protection:
            return False
        idle_s = max(0.0, float(self._idle_probe()))
        return idle_s >= self.active_profile().idle_timeout_s

    def effective_risk_config(self) -> RiskEngineConfigV2:
        """Return active profile RiskEngineConfigV2 constrained by explicit permissions."""
        rc = self.active_profile().risk_config
        allow_lock = rc.allow_auto_emergency_lock or (
            self._permissions.allow_auto_emergency_lock and rc.emergency_action == EmergencyAction.LOCK_WORKSTATION
        )
        # Double-gate: even if profile requests lock, permission must explicitly be True!
        effective_lock = bool(allow_lock and self._permissions.allow_auto_emergency_lock)
        return RiskEngineConfigV2(
            thresholds=rc.thresholds,
            weights=rc.weights,
            min_confidence_floor=rc.min_confidence_floor,
            attack_tau_s=rc.attack_tau_s,
            release_tau_s=rc.release_tau_s,
            extra_face_persist_s=rc.extra_face_persist_s,
            primary_missing_persist_s=rc.primary_missing_persist_s,
            looking_away_persist_s=rc.looking_away_persist_s,
            escalation_debounce_s=rc.escalation_debounce_s,
            recovery_countdown_s=rc.recovery_countdown_s,
            min_shield_hold_s=rc.min_shield_hold_s,
            treat_camera_health_as_risk=rc.treat_camera_health_as_risk,
            emergency_action=rc.emergency_action,
            allow_auto_emergency_lock=effective_lock,
            critical_hold_before_emergency_s=rc.critical_hold_before_emergency_s,
            loop_guard_max_triggers=rc.loop_guard_max_triggers,
            loop_guard_window_s=rc.loop_guard_window_s,
            loop_guard_cooldown_s=rc.loop_guard_cooldown_s,
        )

    def save_state(self, path: Path) -> None:
        """Atomically persist automation mode, permissions, rules, and custom profiles."""
        payload: dict[str, Any] = {
            "schema_version": 2,
            "mode": self._mode.value,
            "active_custom_name": self._active_custom_name,
            "permissions": asdict(self._permissions),
            "rules": [
                {
                    "name": r.name,
                    "mode": r.mode.value,
                    "start_hhmm": r.start_hhmm,
                    "end_hhmm": r.end_hhmm,
                    "weekdays": sorted(r.weekdays),
                    "enabled": r.enabled,
                }
                for r in self._rules
            ],
            "custom_profiles": [
                {
                    "name": p.name,
                    "description": p.description,
                    "policy_multiplier": p.policy_multiplier,
                    "idle_timeout_s": p.idle_timeout_s,
                    "dim_opacity": p.dim_opacity,
                    "shield_opacity": p.shield_opacity,
                    "thresholds": asdict(p.risk_config.thresholds),
                    "weights": asdict(p.risk_config.weights),
                    "emergency_action": p.risk_config.emergency_action.value,
                }
                for p in self._custom_profiles.values()
            ],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(path)

    def load_state(self, path: Path) -> bool:
        """Load persisted automation state with validation; returns False if missing/corrupt."""
        if not path.exists():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            perms_raw = data.get("permissions", {})
            self._permissions = AutomationPermissions(
                allow_auto_warning=bool(perms_raw.get("allow_auto_warning", True)),
                allow_auto_dimming=bool(perms_raw.get("allow_auto_dimming", True)),
                allow_auto_shield=bool(perms_raw.get("allow_auto_shield", True)),
                allow_auto_emergency_lock=bool(perms_raw.get("allow_auto_emergency_lock", False)),
                allow_idle_protection=bool(perms_raw.get("allow_idle_protection", False)),
                allow_schedule_switching=bool(perms_raw.get("allow_schedule_switching", False)),
                allow_startup_launch=bool(perms_raw.get("allow_startup_launch", False)),
                allow_notifications=bool(perms_raw.get("allow_notifications", True)),
            )

            self._custom_profiles.clear()
            for cp in data.get("custom_profiles", []):
                rc = RiskEngineConfigV2(
                    thresholds=RiskThresholds(**cp.get("thresholds", {})).validate(),
                    weights=RiskWeights(**cp.get("weights", {})).validate(),
                    emergency_action=EmergencyAction(cp.get("emergency_action", EmergencyAction.PRIVACY_SHIELD.value)),
                ).validate()
                self._custom_profiles[cp["name"]] = AutomationProfile(
                    mode=AutomationMode.CUSTOM,
                    name=cp["name"],
                    description=cp.get("description", ""),
                    policy_multiplier=float(cp.get("policy_multiplier", 1.0)),
                    idle_timeout_s=float(cp.get("idle_timeout_s", 180.0)),
                    dim_opacity=float(cp.get("dim_opacity", 0.55)),
                    shield_opacity=float(cp.get("shield_opacity", 0.96)),
                    risk_config=rc,
                )

            rules: list[ScheduleRule] = []
            for r in data.get("rules", []):
                rules.append(
                    ScheduleRule(
                        name=r["name"],
                        mode=AutomationMode(r["mode"]),
                        start_hhmm=r["start_hhmm"],
                        end_hhmm=r["end_hhmm"],
                        weekdays=frozenset(int(d) for d in r.get("weekdays", [0, 1, 2, 3, 4])),
                        enabled=bool(r.get("enabled", True)),
                    ).validate()
                )
            self._rules = rules

            saved_mode = AutomationMode(data.get("mode", AutomationMode.WORK.value))
            saved_custom = data.get("active_custom_name")
            if saved_mode == AutomationMode.CUSTOM and saved_custom in self._custom_profiles:
                self._mode = AutomationMode.CUSTOM
                self._active_custom_name = saved_custom
            elif saved_mode != AutomationMode.CUSTOM:
                self._mode = saved_mode
                self._active_custom_name = None
            else:
                self._mode = AutomationMode.WORK
                self._active_custom_name = None
            return True
        except Exception as exc:
            logger.warning("Failed to load automation state safely (%s); using defaults", exc)
            return False
