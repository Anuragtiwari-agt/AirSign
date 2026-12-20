"""AirSign 2.0 automation mode presets & explicit user permission flags."""

from __future__ import annotations

from dataclasses import dataclass, field

from airsign.core.enums import AutomationMode, EmergencyAction
from airsign.risk.risk_engine import RiskEngineConfigV2, RiskThresholds, RiskWeights


@dataclass(frozen=True, slots=True)
class AutomationPermissions:
    """Explicit opt-in permission flags controlling every automated action."""

    allow_auto_warning: bool = True
    allow_auto_dimming: bool = True
    allow_auto_shield: bool = True
    allow_auto_emergency_lock: bool = False  # MUST remain False unless explicitly enabled!
    allow_idle_protection: bool = False
    allow_schedule_switching: bool = False
    allow_startup_launch: bool = False
    allow_notifications: bool = True


@dataclass(frozen=True, slots=True)
class AutomationProfile:
    """Complete risk & automation configuration for a named operating mode."""

    mode: AutomationMode
    name: str
    description: str
    policy_multiplier: float = 1.0
    idle_timeout_s: float = 180.0
    risk_config: RiskEngineConfigV2 = field(default_factory=RiskEngineConfigV2)
    dim_opacity: float = 0.55
    shield_opacity: float = 0.96


def builtin_profiles() -> dict[AutomationMode, AutomationProfile]:
    """Return the 5 canonical built-in AirSign 2.0 operating modes."""
    return {
        AutomationMode.WORK: AutomationProfile(
            mode=AutomationMode.WORK,
            name="Work Mode",
            description="Balanced daily protection with smooth dimming and privacy shield.",
            policy_multiplier=1.0,
            idle_timeout_s=180.0,
            dim_opacity=0.55,
            shield_opacity=0.96,
            risk_config=RiskEngineConfigV2(
                thresholds=RiskThresholds(elevated_min=25.0, high_min=50.0, critical_min=75.0, hysteresis_drop=6.0),
                weights=RiskWeights(),
                extra_face_persist_s=0.40,
                primary_missing_persist_s=1.20,
                looking_away_persist_s=1.50,
                recovery_countdown_s=2.0,
                emergency_action=EmergencyAction.PRIVACY_SHIELD,
                allow_auto_emergency_lock=False,
            ),
        ),
        AutomationMode.STRICT: AutomationProfile(
            mode=AutomationMode.STRICT,
            name="Strict Mode",
            description="Fast escalation and tighter thresholds for high-sensitivity environments.",
            policy_multiplier=1.25,
            idle_timeout_s=90.0,
            dim_opacity=0.70,
            shield_opacity=1.0,
            risk_config=RiskEngineConfigV2(
                thresholds=RiskThresholds(elevated_min=20.0, high_min=42.0, critical_min=65.0, hysteresis_drop=8.0),
                weights=RiskWeights(additional_face=66.0, primary_missing=75.0, looking_away=50.0),
                extra_face_persist_s=0.20,
                primary_missing_persist_s=0.75,
                looking_away_persist_s=1.00,
                recovery_countdown_s=3.0,
                min_shield_hold_s=2.5,
                emergency_action=EmergencyAction.PRIVACY_SHIELD,
                allow_auto_emergency_lock=False,
            ),
        ),
        AutomationMode.MEETING: AutomationProfile(
            mode=AutomationMode.MEETING,
            name="Meeting Mode",
            description="Advisory-first relaxed policy ideal for video calls and screen sharing.",
            policy_multiplier=0.55,
            idle_timeout_s=600.0,
            dim_opacity=0.35,
            shield_opacity=0.92,
            risk_config=RiskEngineConfigV2(
                thresholds=RiskThresholds(elevated_min=35.0, high_min=65.0, critical_min=90.0, hysteresis_drop=8.0),
                weights=RiskWeights(additional_face=42.0, primary_missing=45.0, looking_away=28.0),
                extra_face_persist_s=1.50,
                primary_missing_persist_s=4.00,
                looking_away_persist_s=6.00,
                recovery_countdown_s=1.0,
                emergency_action=EmergencyAction.PRIVACY_SHIELD,
                allow_auto_emergency_lock=False,
            ),
        ),
        AutomationMode.PRESENTATION: AutomationProfile(
            mode=AutomationMode.PRESENTATION,
            name="Presentation Mode",
            description="Prevents disruptive overlays while presenting to a room or audience.",
            policy_multiplier=0.40,
            idle_timeout_s=900.0,
            dim_opacity=0.30,
            shield_opacity=0.90,
            risk_config=RiskEngineConfigV2(
                thresholds=RiskThresholds(elevated_min=40.0, high_min=75.0, critical_min=95.0, hysteresis_drop=10.0),
                weights=RiskWeights(additional_face=35.0, primary_missing=40.0, looking_away=22.0),
                extra_face_persist_s=2.50,
                primary_missing_persist_s=6.00,
                looking_away_persist_s=8.00,
                recovery_countdown_s=1.0,
                emergency_action=EmergencyAction.PRIVACY_SHIELD,
                allow_auto_emergency_lock=False,
            ),
        ),
        AutomationMode.MAXIMUM_PRIVACY: AutomationProfile(
            mode=AutomationMode.MAXIMUM_PRIVACY,
            name="Maximum Privacy Mode",
            description="Aggressive protection for public spaces. Auto OS lock still requires explicit permission.",
            policy_multiplier=1.40,
            idle_timeout_s=45.0,
            dim_opacity=0.80,
            shield_opacity=1.0,
            risk_config=RiskEngineConfigV2(
                thresholds=RiskThresholds(elevated_min=15.0, high_min=35.0, critical_min=55.0, hysteresis_drop=8.0),
                weights=RiskWeights(additional_face=75.0, primary_missing=82.0, looking_away=58.0, camera_health_risk=45.0),
                extra_face_persist_s=0.10,
                primary_missing_persist_s=0.50,
                looking_away_persist_s=0.80,
                recovery_countdown_s=3.5,
                min_shield_hold_s=3.0,
                treat_camera_health_as_risk=True,
                emergency_action=EmergencyAction.LOCK_WORKSTATION,
                allow_auto_emergency_lock=False,  # Still gated by AutomationPermissions!
                critical_hold_before_emergency_s=5.0,
            ),
        ),
    }
