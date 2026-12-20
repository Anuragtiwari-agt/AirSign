"""Phase 3 Demo 1 — PrivacyEngine FSM & Risk Scoring Simulation (no camera required)."""

from __future__ import annotations

from airsign.core.protection_types import PrivacyEngineConfig, PrivacySignalInput
from airsign.privacy.privacy_engine import PrivacyEngine


def main() -> int:
    engine = PrivacyEngine(
        PrivacyEngineConfig(
            extra_face_persist_s=0.3,
            suspicious_debounce_s=0.2,
            min_protection_hold_s=1.0,
            recovery_hold_s=1.0,
            allow_auto_os_lock=False,
        )
    )
    print(f"Initial: {engine.state.value}")

    def step(label: str, sig: PrivacySignalInput) -> None:
        d = engine.process(sig)
        if d.transitioned or label.startswith("*"):
            print(
                f"[{sig.ts_mono:5.1f}s] {label:<28} -> {d.state.value:<18} "
                f"risk={d.risk_score:5.1f} action={d.action.value:<8} reason={d.reason.value} latch={d.manual_latch}"
            )

    engine.start(0.0)
    step("* Armed", PrivacySignalInput(ts_mono=0.2, looking_at_screen=True))

    # Sustained looking away -> SUSPICIOUS
    for t in (0.4, 0.7, 1.0, 1.4, 1.8):
        step("Looking away", PrivacySignalInput(ts_mono=t, looking_away=True))

    # Extra face -> PROTECTION_ACTIVE (OVERLAY)
    for t in (2.0, 2.2, 2.5, 2.8):
        step("Extra face", PrivacySignalInput(ts_mono=t, extra_face_detected=True))

    # Threat clears -> min hold -> RECOVERY_PENDING -> MONITORING
    for t in (3.0, 3.5, 4.0, 4.5, 5.2, 6.0, 6.5, 7.2):
        step("Safe recovery", PrivacySignalInput(ts_mono=t, looking_at_screen=True))

    # Palm gesture instant trigger
    step("* Palm gesture", PrivacySignalInput(ts_mono=8.0, palm_gesture_triggered=True))
    step("* Explicit recover", PrivacySignalInput(ts_mono=8.5, recovery_requested=True))

    # Manual hotkey latch does NOT auto-recover
    step("* Panic hotkey", PrivacySignalInput(ts_mono=9.0, manual_hotkey_triggered=True))
    step("* Safe wait (latched)", PrivacySignalInput(ts_mono=15.0, looking_at_screen=True))
    step("* Recovery hotkey", PrivacySignalInput(ts_mono=15.5, recovery_requested=True))

    # Camera disconnect -> ERROR -> auto-recover when reconnected
    step("* Camera lost", PrivacySignalInput(ts_mono=16.0, camera_connected=False))
    step("* Camera reconnected", PrivacySignalInput(ts_mono=17.0, camera_connected=True, looking_at_screen=True))

    # Pause & stop
    d_pause = engine.pause(18.0)
    print(f"[18.0s] * User pause                 -> {d_pause.state.value}")
    d_stop = engine.stop(19.0)
    print(f"[19.0s] * Clean stop                 -> {d_stop.state.value}")
    print(f"\nTotal valid transitions recorded: {len(engine.transition_history)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
