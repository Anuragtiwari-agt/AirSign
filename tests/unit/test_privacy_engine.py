"""Unit tests for Phase 3 PrivacyEngine FSM, thresholds, safety gates, and loop guard."""

from __future__ import annotations

from airsign.core.enums import (
    AppPolicyDecision,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)
from airsign.core.protection_types import PrivacyEngineConfig, PrivacySignalInput
from airsign.privacy.privacy_engine import VALID_TRANSITIONS, PrivacyEngine


def test_full_lifecycle_monitoring_suspicious_protect_recover() -> None:
    cfg = PrivacyEngineConfig(
        extra_face_persist_s=0.2,
        looking_away_persist_s=0.2,
        suspicious_debounce_s=0.2,
        min_protection_hold_s=1.0,
        recovery_hold_s=1.0,
        attack_tau_s=0.0,
        release_tau_s=0.0,
    )
    eng = PrivacyEngine(cfg)
    assert eng.state == ProtectionState.IDLE

    eng.start(0.0)
    assert eng.state == ProtectionState.MONITORING

    # Looking away persists past 0.2s -> elevates to SUSPICIOUS (weight 55 >= 35, < 65)
    eng.process(PrivacySignalInput(ts_mono=0.2, looking_away=True))
    eng.process(PrivacySignalInput(ts_mono=0.4, looking_away=True))
    d_susp = eng.process(PrivacySignalInput(ts_mono=0.65, looking_away=True))
    assert d_susp.state == ProtectionState.SUSPICIOUS
    assert d_susp.action == ProtectionAction.DIM

    # Extra face persists past 0.2s -> escalates to PROTECTION_ACTIVE (OVERLAY)
    eng.process(PrivacySignalInput(ts_mono=0.8, extra_face_detected=True))
    d_prot = eng.process(PrivacySignalInput(ts_mono=1.05, extra_face_detected=True))
    assert d_prot.state == ProtectionState.PROTECTION_ACTIVE
    assert d_prot.action == ProtectionAction.OVERLAY
    assert d_prot.reason == ThreatReason.EXTRA_FACE

    # Safe before min hold -> remains PROTECTION_ACTIVE
    d_hold = eng.process(PrivacySignalInput(ts_mono=1.6, looking_at_screen=True))
    assert d_hold.state == ProtectionState.PROTECTION_ACTIVE

    # After min hold -> RECOVERY_PENDING
    d_rec_pend = eng.process(PrivacySignalInput(ts_mono=2.2, looking_at_screen=True))
    assert d_rec_pend.state == ProtectionState.RECOVERY_PENDING

    # After recovery hold -> MONITORING
    d_rec = eng.process(PrivacySignalInput(ts_mono=3.4, looking_at_screen=True))
    assert d_rec.state == ProtectionState.MONITORING
    assert d_rec.action == ProtectionAction.NONE


def test_manual_hotkey_latch_never_auto_recovers() -> None:
    eng = PrivacyEngine(PrivacyEngineConfig(min_protection_hold_s=0.5, recovery_hold_s=0.5))
    eng.start(0.0)

    d = eng.process(PrivacySignalInput(ts_mono=1.0, manual_hotkey_triggered=True))
    assert d.state == ProtectionState.PROTECTION_ACTIVE
    assert d.manual_latch is True

    # Even 60s of safe frames must NOT dismiss a manual latch
    d_wait = eng.process(PrivacySignalInput(ts_mono=61.0, looking_at_screen=True))
    assert d_wait.state == ProtectionState.PROTECTION_ACTIVE
    assert d_wait.manual_latch is True

    # Explicit recovery hotkey clears latch cleanly
    d_done = eng.process(PrivacySignalInput(ts_mono=61.5, recovery_requested=True))
    assert d_done.state == ProtectionState.MONITORING
    assert d_done.manual_latch is False


def test_auto_os_lock_blocked_unless_explicitly_enabled() -> None:
    cfg_safe = PrivacyEngineConfig(
        allow_auto_os_lock=False,
        action_extra_face=ProtectionAction.LOCK_OS,
        extra_face_persist_s=0.1,
        auto_lock_after_s=1.0,
        attack_tau_s=0.0,
    )
    eng = PrivacyEngine(cfg_safe)
    eng.start(0.0)
    eng.process(PrivacySignalInput(ts_mono=1.0, extra_face_detected=True))
    d = eng.process(PrivacySignalInput(ts_mono=1.2, extra_face_detected=True))
    assert d.state == ProtectionState.PROTECTION_ACTIVE
    # Downgraded to safe OVERLAY because allow_auto_os_lock=False!
    assert d.action == ProtectionAction.OVERLAY

    # Manual lock always succeeds regardless of allow_auto_os_lock
    d_man = eng.process(PrivacySignalInput(ts_mono=2.0, manual_lock_requested=True))
    assert d_man.action == ProtectionAction.LOCK_OS

    # Explicit opt-in enables automatic OS lock after auto_lock_after_s
    cfg_optin = PrivacyEngineConfig(
        allow_auto_os_lock=True,
        extra_face_persist_s=0.1,
        auto_lock_after_s=2.0,
        lock_cooldown_s=5.0,
        attack_tau_s=0.0,
    )
    eng2 = PrivacyEngine(cfg_optin)
    eng2.start(0.0)
    eng2.process(PrivacySignalInput(ts_mono=1.0, extra_face_detected=True))
    eng2.process(PrivacySignalInput(ts_mono=1.2, extra_face_detected=True))
    d_before = eng2.process(PrivacySignalInput(ts_mono=2.5, extra_face_detected=True))
    assert d_before.action != ProtectionAction.LOCK_OS
    d_after = eng2.process(PrivacySignalInput(ts_mono=3.5, extra_face_detected=True))
    assert d_after.action == ProtectionAction.LOCK_OS


def test_anti_loop_guard_trips_on_rapid_activations() -> None:
    cfg = PrivacyEngineConfig(
        loop_guard_max_triggers=3,
        loop_guard_window_s=10.0,
        loop_guard_cooldown_s=5.0,
    )
    eng = PrivacyEngine(cfg)
    eng.start(0.0)
    for i in range(3):
        eng.process(PrivacySignalInput(ts_mono=i * 0.5 + 0.1, palm_gesture_triggered=True))
        eng.process(PrivacySignalInput(ts_mono=i * 0.5 + 0.2, recovery_requested=True))

    d_blocked = eng.process(PrivacySignalInput(ts_mono=2.0, palm_gesture_triggered=True))
    assert d_blocked.loop_guard_active is True
    assert d_blocked.state == ProtectionState.MONITORING


def test_camera_disconnect_error_recovery_and_excluded_app() -> None:
    eng = PrivacyEngine(PrivacyEngineConfig(attack_tau_s=0.0))
    eng.start(0.0)

    d_err = eng.process(PrivacySignalInput(ts_mono=1.0, camera_connected=False))
    assert d_err.state == ProtectionState.ERROR

    # Manual panic still works even when camera is disconnected!
    d_panic = eng.process(PrivacySignalInput(ts_mono=1.5, camera_connected=False, manual_hotkey_triggered=True))
    assert d_panic.state == ProtectionState.PROTECTION_ACTIVE
    assert d_panic.manual_latch is True

    # Recover clears manual latch back to ERROR if camera still missing
    d_rec_err = eng.process(PrivacySignalInput(ts_mono=2.0, camera_connected=False, recovery_requested=True))
    assert d_rec_err.state == ProtectionState.ERROR

    # Camera reconnects -> MONITORING automatically
    d_ok = eng.process(PrivacySignalInput(ts_mono=3.0, camera_connected=True))
    assert d_ok.state == ProtectionState.MONITORING

    # Excluded app suppresses automatic visual threats
    d_excl = eng.process(
        PrivacySignalInput(ts_mono=4.0, extra_face_detected=True, app_policy_decision=AppPolicyDecision.EXCLUDED)
    )
    assert d_excl.state == ProtectionState.MONITORING

    # Verify all recorded transitions obey VALID_TRANSITIONS
    for t in eng.transition_history:
        assert t.new_state in VALID_TRANSITIONS[t.prev_state]
