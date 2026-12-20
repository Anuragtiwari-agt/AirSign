"""Unit tests for AirSign 2.0 AutomationController (presets, permissions, schedules, idle, persistence)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from airsign.automation.profiles import AutomationPermissions, AutomationProfile, builtin_profiles
from airsign.automation.scheduler import AutomationController, ScheduleRule
from airsign.core.enums import AutomationMode, EmergencyAction
from airsign.risk.risk_engine import RiskEngineConfigV2, RiskThresholds


def test_all_five_builtin_modes_exist_and_auto_lock_defaults_off() -> None:
    presets = builtin_profiles()
    for m in (
        AutomationMode.WORK,
        AutomationMode.STRICT,
        AutomationMode.MEETING,
        AutomationMode.PRESENTATION,
        AutomationMode.MAXIMUM_PRIVACY,
    ):
        assert m in presets
        assert not presets[m].risk_config.allow_auto_emergency_lock

    ctrl = AutomationController()
    assert not ctrl.permissions.allow_auto_emergency_lock
    ctrl.set_mode(AutomationMode.MAXIMUM_PRIVACY)
    assert not ctrl.effective_risk_config().allow_auto_emergency_lock

    # Double-gate: only turns on when explicit permission granted
    ctrl.set_permissions(AutomationPermissions(allow_auto_emergency_lock=True))
    assert ctrl.effective_risk_config().allow_auto_emergency_lock


def test_schedule_daytime_overnight_and_permission_gate() -> None:
    ctrl = AutomationController()
    ctrl.set_schedule_rules(
        [
            ScheduleRule("WorkDay", AutomationMode.STRICT, "09:00", "17:00", weekdays=frozenset({0, 1, 2, 3, 4})),
            ScheduleRule("Night", AutomationMode.MAXIMUM_PRIVACY, "22:00", "06:00", weekdays=frozenset({0, 1, 2, 3, 4, 5, 6})),
        ]
    )
    mon_10am = datetime(2026, 12, 21, 10, 0)  # Monday
    tue_02am = datetime(2026, 12, 22, 2, 0)   # Tuesday 2am (overnight)

    # Disabled until explicit permission
    assert ctrl.evaluate_schedule(mon_10am) is None

    ctrl.set_permissions(AutomationPermissions(allow_schedule_switching=True))
    assert ctrl.evaluate_schedule(mon_10am) == AutomationMode.STRICT
    assert ctrl.evaluate_schedule(tue_02am) == AutomationMode.MAXIMUM_PRIVACY


def test_idle_protection_permission_gate() -> None:
    idle_s = [300.0]
    ctrl = AutomationController(idle_probe=lambda: idle_s[0])
    assert not ctrl.is_idle_triggered()  # off by default

    ctrl.set_permissions(AutomationPermissions(allow_idle_protection=True))
    assert ctrl.is_idle_triggered()
    idle_s[0] = 10.0
    assert not ctrl.is_idle_triggered()


def test_custom_profile_atomic_persistence_and_restart_recovery(tmp_path: Path) -> None:
    path = tmp_path / "automation_state.json"
    ctrl = AutomationController()
    custom = AutomationProfile(
        mode=AutomationMode.CUSTOM,
        name="CoffeeShop",
        description="Extra cautious on public Wi-Fi",
        policy_multiplier=1.3,
        idle_timeout_s=60.0,
        risk_config=RiskEngineConfigV2(
            thresholds=RiskThresholds(elevated_min=18.0, high_min=40.0, critical_min=60.0),
            emergency_action=EmergencyAction.PRIVACY_SHIELD,
        ),
    )
    ctrl.register_custom_profile(custom)
    ctrl.set_mode(AutomationMode.CUSTOM, custom_name="CoffeeShop")
    ctrl.set_permissions(AutomationPermissions(allow_idle_protection=True, allow_schedule_switching=True))
    ctrl.set_schedule_rules([ScheduleRule("Evening", AutomationMode.STRICT, "18:00", "21:00")])
    ctrl.save_state(path)

    restored = AutomationController()
    assert restored.load_state(path)
    assert restored.mode == AutomationMode.CUSTOM
    assert restored.active_profile().name == "CoffeeShop"
    assert restored.permissions.allow_idle_protection
    assert len(restored.schedule_rules) == 1
