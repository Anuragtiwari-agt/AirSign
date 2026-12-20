"""Unit tests for RiskEngineV2 (scoring, dependency de-duplication, Levels 0-4, hysteresis)."""

from __future__ import annotations

import pytest

from airsign.core.enums import (
    EmergencyAction,
    FrameQuality,
    GestureType,
    ObserverViewingLikelihood,
    ProtectionLevel,
    RiskTier,
)
from airsign.core.errors import ConfigValidationError
from airsign.risk.risk_engine import (
    RiskEngineConfigV2,
    RiskEngineV2,
    RiskSignalInputV2,
    RiskThresholds,
)


def test_threshold_validation_and_default_bands() -> None:
    t = RiskThresholds()
    assert t.classify(0) == RiskTier.LOW
    assert t.classify(24.9) == RiskTier.LOW
    assert t.classify(25) == RiskTier.ELEVATED
    assert t.classify(49.9) == RiskTier.ELEVATED
    assert t.classify(50) == RiskTier.HIGH
    assert t.classify(74.9) == RiskTier.HIGH
    assert t.classify(75) == RiskTier.CRITICAL
    assert t.classify(100) == RiskTier.CRITICAL

    with pytest.raises(ConfigValidationError):
        RiskThresholds(elevated_min=60, high_min=50, critical_min=80).validate()
    with pytest.raises(ConfigValidationError):
        RiskThresholds(elevated_min=20, high_min=50, critical_min=120).validate()


def test_no_double_counting_correlated_signals() -> None:
    eng = RiskEngineV2(RiskEngineConfigV2(attack_tau_s=0.0, release_tau_s=0.0, escalation_debounce_s=0.0))

    # 1. Observer orientation WITHOUT additional face must contribute 0 points
    r_orient_only = eng.evaluate(
        RiskSignalInputV2(
            ts_mono=0.0,
            additional_face_count=0,
            observer_likelihood=ObserverViewingLikelihood.ELEVATED,
            observer_score=1.0,
        )
    )
    assert r_orient_only.risk_score == 0.0
    assert r_orient_only.tier == RiskTier.LOW

    # 2. Additional face + multiple faces + elevated orientation capped by extra_face_group_cap (88)
    r_group = eng.evaluate(
        RiskSignalInputV2(
            ts_mono=1.0,
            additional_face_count=5,
            face_confidence=1.0,
            observer_likelihood=ObserverViewingLikelihood.ELEVATED,
            observer_score=1.0,
        )
    )
    assert r_group.raw_risk_score <= eng.config.weights.extra_face_group_cap
    assert len([c for c in r_group.contributors if c.signal == "additional_face_group"]) == 1

    # 3. looking_away MUST be suppressed when primary_face_missing is True
    eng.reset()
    r_miss = eng.evaluate(
        RiskSignalInputV2(
            ts_mono=2.0,
            primary_face_missing=True,
            primary_missing_duration_s=2.0,
            looking_away=True,
            looking_away_duration_s=5.0,
        )
    )
    signals = {c.signal for c in r_miss.contributors}
    assert "primary_missing" in signals
    assert "looking_away" not in signals
    assert "not a calibrated probability" in r_miss.score_note.lower()


def test_degraded_camera_does_not_hallucinate_threats_by_default() -> None:
    eng = RiskEngineV2(RiskEngineConfigV2(attack_tau_s=0.0, release_tau_s=0.0))
    res = eng.evaluate(
        RiskSignalInputV2(
            ts_mono=0.0,
            camera_connected=False,
            frame_quality=FrameQuality.FROZEN,
            additional_face_count=2,
            primary_face_missing=True,
        )
    )
    assert res.is_degraded_camera
    assert res.is_uncertain
    assert res.risk_score == 0.0
    assert res.protection_level == ProtectionLevel.LEVEL_0_MONITORING


def test_confidence_scaling_and_tier_levels_0_to_4_with_permission_gate() -> None:
    cfg = RiskEngineConfigV2(
        attack_tau_s=0.0,
        release_tau_s=0.0,
        escalation_debounce_s=0.0,
        emergency_action=EmergencyAction.LOCK_WORKSTATION,
        allow_auto_emergency_lock=True,
        critical_hold_before_emergency_s=2.0,
        min_shield_hold_s=0.0,
        recovery_countdown_s=1.0,
    )
    eng = RiskEngineV2(cfg)

    # Low vs High confidence changes score meaningfully
    r_low_c = eng.evaluate(RiskSignalInputV2(ts_mono=0.0, additional_face_count=1, face_confidence=0.1))
    eng.reset()
    r_high_c = eng.evaluate(RiskSignalInputV2(ts_mono=0.0, additional_face_count=1, face_confidence=1.0))
    assert r_high_c.risk_score > r_low_c.risk_score

    # Escalate to CRITICAL without emergency permission -> stays LEVEL 3!
    eng.reset()
    eng.evaluate(RiskSignalInputV2(ts_mono=0.0, additional_face_count=2, face_confidence=1.0, observer_score=1.0, emergency_permission_granted=False))
    r_persisted = eng.evaluate(RiskSignalInputV2(ts_mono=0.5, additional_face_count=2, face_confidence=1.0, observer_score=1.0, emergency_permission_granted=False))
    assert r_persisted.tier == RiskTier.CRITICAL
    r_no_perm = eng.evaluate(RiskSignalInputV2(ts_mono=3.0, additional_face_count=2, face_confidence=1.0, observer_score=1.0, emergency_permission_granted=False))
    assert r_no_perm.tier == RiskTier.CRITICAL
    assert r_no_perm.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
    assert r_no_perm.emergency_action is None

    # With explicit emergency permission & hold elapsed -> LEVEL 4 LOCK_WORKSTATION
    r_em = eng.evaluate(RiskSignalInputV2(ts_mono=3.5, additional_face_count=2, face_confidence=1.0, observer_score=1.0, emergency_permission_granted=True))
    assert r_em.protection_level == ProtectionLevel.LEVEL_4_EMERGENCY
    assert r_em.emergency_action == EmergencyAction.LOCK_WORKSTATION


def test_recovery_hysteresis_and_countdown() -> None:
    cfg = RiskEngineConfigV2(
        attack_tau_s=0.0,
        release_tau_s=0.0,
        escalation_debounce_s=0.0,
        min_shield_hold_s=0.5,
        recovery_countdown_s=1.5,
    )
    eng = RiskEngineV2(cfg)
    eng.evaluate(RiskSignalInputV2(ts_mono=0.0, additional_face_count=2, face_confidence=1.0, observer_score=1.0))
    r_crit = eng.evaluate(RiskSignalInputV2(ts_mono=0.5, additional_face_count=2, face_confidence=1.0, observer_score=1.0))
    assert r_crit.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD

    # Clear signals: hold hasn't elapsed yet (shield entered at t=0.5, min_shield_hold_s=0.5)
    r_hold = eng.evaluate(RiskSignalInputV2(ts_mono=0.7))
    assert r_hold.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
    assert r_hold.recovery_countdown_s > 0.0

    # After hold (t=1.1), countdown starts (1.5s)
    r_cd = eng.evaluate(RiskSignalInputV2(ts_mono=1.1))
    assert r_cd.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
    assert r_cd.recovery_countdown_s == pytest.approx(1.5, abs=0.05)

    # Halfway through countdown -> still shielded
    r_mid = eng.evaluate(RiskSignalInputV2(ts_mono=1.9))
    assert r_mid.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD
    assert 0.5 < r_mid.recovery_countdown_s < 0.9

    # Countdown completed -> steps cleanly back to LEVEL 0
    r_ok = eng.evaluate(RiskSignalInputV2(ts_mono=2.7))
    assert r_ok.protection_level == ProtectionLevel.LEVEL_0_MONITORING
    assert r_ok.tier == RiskTier.LOW


def test_gesture_latch_and_manual_recovery_and_state_export() -> None:
    eng = RiskEngineV2()
    r_g = eng.evaluate(RiskSignalInputV2(ts_mono=0.0, gesture_triggered=True, gesture_type=GestureType.OPEN_PALM))
    assert r_g.manual_latch
    assert r_g.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD

    # Stays latched even with zero threats
    r_stay = eng.evaluate(RiskSignalInputV2(ts_mono=10.0))
    assert r_stay.manual_latch
    assert r_stay.protection_level == ProtectionLevel.LEVEL_3_PRIVACY_SHIELD

    # Export/restore never restores stale latch across restarts
    exported = eng.export_state()
    eng2 = RiskEngineV2()
    eng2.restore_state(exported)
    assert not eng2.manual_latch
    assert eng2.protection_level == ProtectionLevel.LEVEL_0_MONITORING

    # Explicit manual recovery clears latch
    r_rec = eng.evaluate(RiskSignalInputV2(ts_mono=11.0, manual_recover=True))
    assert not r_rec.manual_latch
    assert r_rec.protection_level == ProtectionLevel.LEVEL_0_MONITORING
