"""Unit tests for AirSign 2.0 GestureRecognizerV2 (all 5 gestures + dwell + cooldown)."""

from __future__ import annotations

from tests.conftest import make_closed_fist_hand, make_open_palm_hand

from airsign.analysis.gesture_recognizer_v2 import GestureConfigV2, GestureRecognizerV2
from airsign.core.enums import GestureType
from airsign.core.events import Point3D, RawHandDetection


def _make_two_fingers_hand(confidence: float = 0.92) -> RawHandDetection:
    wx, wy = 0.5, 0.72

    def p(dx: float, dy: float) -> Point3D:
        return Point3D(x=wx + dx, y=wy + dy, z=0.0)

    pts = [
        p(0.00, 0.00),
        # Thumb folded across palm
        p(-0.04, -0.03), p(-0.06, -0.07), p(-0.04, -0.10), p(-0.01, -0.10),
        # Index extended
        p(-0.055, -0.15), p(-0.075, -0.22), p(-0.095, -0.29), p(-0.115, -0.35),
        # Middle extended (with clear V gap)
        p(0.005, -0.16), p(0.020, -0.24), p(0.035, -0.31), p(0.050, -0.38),
        # Ring curled
        p(0.05, -0.14), p(0.05, -0.19), p(0.04, -0.14), p(0.04, -0.11),
        # Pinky curled
        p(0.09, -0.12), p(0.09, -0.16), p(0.07, -0.13), p(0.06, -0.10),
    ]
    return RawHandDetection(landmarks=tuple(pts), handedness="Right", confidence=confidence)


def _make_thumbs_up_hand(confidence: float = 0.92) -> RawHandDetection:
    wx, wy = 0.5, 0.72

    def p(dx: float, dy: float) -> Point3D:
        return Point3D(x=wx + dx, y=wy + dy, z=0.0)

    pts = [
        p(0.00, 0.00),
        # Thumb straight up clearly above thumb_mcp
        p(-0.04, -0.05), p(-0.05, -0.11), p(-0.05, -0.18), p(-0.05, -0.25),
        # All 4 non-thumb fingers curled tightly
        p(-0.05, -0.14), p(-0.05, -0.19), p(-0.04, -0.14), p(-0.04, -0.11),
        p(0.00, -0.15),  p(0.00, -0.20),  p(0.00, -0.14),  p(0.00, -0.11),
        p(0.05, -0.14),  p(0.05, -0.19),  p(0.04, -0.14),  p(0.04, -0.11),
        p(0.09, -0.12),  p(0.09, -0.16),  p(0.07, -0.13),  p(0.06, -0.10),
    ]
    return RawHandDetection(landmarks=tuple(pts), handedness="Right", confidence=confidence)


def test_open_palm_dwell_edge_trigger_and_cooldown() -> None:
    rec = GestureRecognizerV2(GestureConfigV2(dwell_time_s=0.40, cooldown_s=2.0))
    palm = (make_open_palm_hand(),)

    r1 = rec.update(palm, ts_mono=0.0)
    assert r1.gesture == GestureType.OPEN_PALM
    assert not r1.triggered
    assert r1.dwell_progress == 0.0

    r2 = rec.update(palm, ts_mono=0.45)
    assert r2.gesture == GestureType.OPEN_PALM
    assert r2.triggered

    # Holding stays edge-suppressed
    r3 = rec.update(palm, ts_mono=0.60)
    assert not r3.triggered
    assert r3.cooldown_remaining_s > 1.0

    # Dropping hand re-arms, but cooldown still blocks until t >= 2.45
    rec.update((), ts_mono=0.80)
    rec.update((), ts_mono=0.90)
    rec.update(palm, ts_mono=1.20)
    r_cd = rec.update(palm, ts_mono=1.70)
    assert not r_cd.triggered

    # After cooldown expires, re-trigger works
    rec.update((), ts_mono=2.10)
    rec.update((), ts_mono=2.20)
    rec.update(palm, ts_mono=2.60)
    r_ok = rec.update(palm, ts_mono=3.10)
    assert r_ok.triggered


def test_two_fingers_thumbs_up_and_closed_fist() -> None:
    rec = GestureRecognizerV2(GestureConfigV2(dwell_time_s=0.20, cooldown_s=0.5))

    two = (_make_two_fingers_hand(),)
    rec.update(two, 0.0)
    r_two = rec.update(two, 0.25)
    assert r_two.gesture == GestureType.TWO_FINGERS
    assert r_two.triggered

    rec.reset()
    tu = (_make_thumbs_up_hand(),)
    rec.update(tu, 1.0)
    r_tu = rec.update(tu, 1.25)
    assert r_tu.gesture == GestureType.THUMBS_UP
    assert r_tu.triggered

    rec.reset()
    fist = (make_closed_fist_hand(),)
    rec.update(fist, 2.0)
    r_fist = rec.update(fist, 2.25)
    assert r_fist.gesture == GestureType.CLOSED_FIST
    assert r_fist.triggered


def test_hand_wave_oscillation_triggers_without_misfiring_open_palm() -> None:
    rec = GestureRecognizerV2(
        GestureConfigV2(
            dwell_time_s=0.60,
            cooldown_s=2.0,
            wave_window_s=1.2,
            wave_min_delta_x=0.05,
            wave_min_reversals=3,
        )
    )
    # Oscillate wrist left-right-left-right-left rapidly
    xs = [0.40, 0.52, 0.39, 0.53, 0.38]
    triggered_wave = False
    triggered_palm = False
    for i, wx in enumerate(xs):
        res = rec.update((make_open_palm_hand(wrist_x=wx),), ts_mono=i * 0.12)
        if res.triggered:
            if res.gesture == GestureType.HAND_WAVE:
                triggered_wave = True
            elif res.gesture == GestureType.OPEN_PALM:
                triggered_palm = True

    assert triggered_wave
    assert not triggered_palm
