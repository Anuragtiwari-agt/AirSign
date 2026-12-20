"""AirSign 2.0 Application Guard — per-application privacy profiles & event tracking.

Honest platform guarantee:
  Windows does NOT provide a universal API to pause, redact, or blur arbitrary
  third-party applications. AppGuard adjusts AirSign's own sensitivity multiplier
  and protection level policy based on the foreground process basename, and
  NEVER terminates, injects into, or logs window titles from other processes.
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass

from airsign.core.enums import AppPolicyDecision, ProtectionLevel
from airsign.core.errors import ConfigValidationError
from airsign.core.protection_types import ActiveAppInfo
from airsign.protection.window_controller import (
    ForegroundWindowProbe,
    WindowsForegroundProbe,
)

logger = logging.getLogger("airsign.protection.app_guard")

_VALID_PROFILE_MODES = frozenset({"normal", "protect", "strict", "exclude"})


@dataclass(frozen=True, slots=True)
class AppProfile:
    """Per-application privacy policy profile."""

    process_name: str
    mode: str = "protect"  # "normal" | "protect" | "strict" | "exclude"
    sensitivity_multiplier: float = 1.0  # [0.0 .. 2.0]
    min_level_override: ProtectionLevel | None = None
    notes: str = ""

    def normalized(self) -> AppProfile:
        proc = self.process_name.strip().lower()
        if not proc:
            raise ConfigValidationError("AppProfile.process_name cannot be empty")
        if self.mode not in _VALID_PROFILE_MODES:
            raise ConfigValidationError(f"Unsupported AppProfile mode '{self.mode}'")
        if not (0.0 <= self.sensitivity_multiplier <= 2.0):
            raise ConfigValidationError("sensitivity_multiplier must be in [0.0, 2.0]")
        return AppProfile(
            process_name=proc,
            mode=self.mode,
            sensitivity_multiplier=round(self.sensitivity_multiplier, 3),
            min_level_override=self.min_level_override,
            notes=self.notes.strip(),
        )


@dataclass(frozen=True, slots=True)
class AppGuardEvaluation:
    """Result of evaluating the active foreground application."""

    decision: AppPolicyDecision
    sensitivity_multiplier: float
    min_level_override: ProtectionLevel | None
    app_excluded: bool
    active_app: ActiveAppInfo | None
    matched_profile: AppProfile | None


@dataclass(frozen=True, slots=True)
class AppGuardEvent:
    """Minimal metadata-only audit entry (never stores window titles or screenshots)."""

    ts_mono: float
    process_name: str
    pid: int
    decision: AppPolicyDecision
    profile_mode: str
    protection_level: ProtectionLevel
    risk_score: float


_DEFAULT_PROFILES: tuple[AppProfile, ...] = (
    AppProfile("keepassxc.exe", mode="strict", sensitivity_multiplier=1.35, notes="Password manager"),
    AppProfile("1password.exe", mode="strict", sensitivity_multiplier=1.35, notes="Password manager"),
    AppProfile("bitwarden.exe", mode="strict", sensitivity_multiplier=1.35, notes="Password manager"),
    AppProfile("windowsterminal.exe", mode="protect", sensitivity_multiplier=1.15, notes="Terminal session"),
    AppProfile("powershell.exe", mode="protect", sensitivity_multiplier=1.15, notes="Shell session"),
    AppProfile("zoom.exe", mode="exclude", sensitivity_multiplier=0.0, notes="Video meeting"),
    AppProfile("teams.exe", mode="exclude", sensitivity_multiplier=0.0, notes="Video meeting"),
    AppProfile("ms-teams.exe", mode="exclude", sensitivity_multiplier=0.0, notes="Video meeting"),
)


class AppGuard:
    """Manages per-application privacy profiles and tracks protection events."""

    def __init__(
        self,
        *,
        probe: ForegroundWindowProbe | None = None,
        profiles: tuple[AppProfile, ...] | list[AppProfile] | None = None,
        max_events: int = 200,
    ) -> None:
        self._probe: ForegroundWindowProbe = probe if probe is not None else WindowsForegroundProbe()
        self._profiles: dict[str, AppProfile] = {}
        self._events: deque[AppGuardEvent] = deque(maxlen=max(10, max_events))
        self._last_recorded_key: tuple[str, AppPolicyDecision, ProtectionLevel] | None = None

        source = _DEFAULT_PROFILES if profiles is None else profiles
        for prof in source:
            self.upsert_profile(prof)

    def upsert_profile(self, profile: AppProfile) -> AppProfile:
        norm = profile.normalized()
        self._profiles[norm.process_name] = norm
        return norm

    def remove_profile(self, process_name: str) -> bool:
        return self._profiles.pop(process_name.strip().lower(), None) is not None

    def get_profile(self, process_name: str) -> AppProfile | None:
        return self._profiles.get(process_name.strip().lower())

    def list_profiles(self) -> tuple[AppProfile, ...]:
        return tuple(sorted(self._profiles.values(), key=lambda p: p.process_name))

    @property
    def event_history(self) -> tuple[AppGuardEvent, ...]:
        return tuple(self._events)

    def clear_events(self) -> None:
        self._events.clear()
        self._last_recorded_key = None

    def get_active_app(self) -> ActiveAppInfo | None:
        return self._probe.get_active_app()

    def evaluate(self, app: ActiveAppInfo | None = None) -> AppGuardEvaluation:
        active = app if app is not None else self.get_active_app()
        if active is None:
            return AppGuardEvaluation(
                decision=AppPolicyDecision.NORMAL,
                sensitivity_multiplier=1.0,
                min_level_override=None,
                app_excluded=False,
                active_app=None,
                matched_profile=None,
            )

        prof = self._profiles.get(active.process_name.strip().lower())
        if prof is None:
            return AppGuardEvaluation(
                decision=AppPolicyDecision.NORMAL,
                sensitivity_multiplier=1.0,
                min_level_override=None,
                app_excluded=False,
                active_app=active,
                matched_profile=None,
            )

        if prof.mode == "exclude":
            return AppGuardEvaluation(
                decision=AppPolicyDecision.EXCLUDED,
                sensitivity_multiplier=0.0,
                min_level_override=None,
                app_excluded=True,
                active_app=active,
                matched_profile=prof,
            )

        if prof.mode == "strict":
            return AppGuardEvaluation(
                decision=AppPolicyDecision.PROTECTED_STRICT,
                sensitivity_multiplier=prof.sensitivity_multiplier,
                min_level_override=prof.min_level_override,
                app_excluded=False,
                active_app=active,
                matched_profile=prof,
            )

        if prof.mode == "protect":
            return AppGuardEvaluation(
                decision=AppPolicyDecision.NORMAL,
                sensitivity_multiplier=prof.sensitivity_multiplier,
                min_level_override=prof.min_level_override,
                app_excluded=False,
                active_app=active,
                matched_profile=prof,
            )

        return AppGuardEvaluation(
            decision=AppPolicyDecision.NORMAL,
            sensitivity_multiplier=prof.sensitivity_multiplier,
            min_level_override=None,
            app_excluded=False,
            active_app=active,
            matched_profile=prof,
        )

    def record_event(
        self,
        *,
        ts_mono: float,
        evaluation: AppGuardEvaluation,
        protection_level: ProtectionLevel,
        risk_score: float,
    ) -> AppGuardEvent | None:
        """Record state/app transitions as minimal metadata (never logs window titles)."""
        if evaluation.active_app is None:
            return None
        proc = evaluation.active_app.process_name.lower()
        key = (proc, evaluation.decision, protection_level)
        if key == self._last_recorded_key:
            return None
        self._last_recorded_key = key

        evt = AppGuardEvent(
            ts_mono=ts_mono,
            process_name=proc,
            pid=evaluation.active_app.pid,
            decision=evaluation.decision,
            profile_mode=evaluation.matched_profile.mode if evaluation.matched_profile else "default",
            protection_level=protection_level,
            risk_score=round(risk_score, 1),
        )
        self._events.append(evt)
        return evt
