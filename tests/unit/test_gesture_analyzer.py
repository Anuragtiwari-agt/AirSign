"""Unit tests for open-palm GestureAnalyzer."""

from __future__ import annotations

from airsign.core.config import GestureConfig
from airsign.core.enums import GestureType
from airsign.privacy.gesture_analyzer import GestureAnalyzer
from conftest import make_closed_fist_hand, make_open_palm_hand


def test_open_palm_dwell_triggers_once_then_cooldown() -> None:
    cfg = GestureConfig(dwell_time_s=0.40, cooldown_s=2.0, dropout_tolerance_frames=1)
    ga = GestureAnalyzer(cfg)
    palm = make_open_palm_hand()

    s0 = ga.update((palm,), ts_mono=0.0)
    assert s0.gesture == GestureType.OPEN_PALM
    assert s0.dwell_progress == 0.0
    assert s0.instant_privacy_trigger is False

    s1 = ga.update((palm,), ts_mono=0.25)
    assert 0.5 < s1.dwell_progress < 0.7
    assert s1.triggered is False

    # Brief 1-frame dropout tolerated without losing dwell progress
    s_drop = ga.update((), ts_mono=0.30)
    assert s_drop.dwell_progress > 0.5

    # Dwell completes -> fires single rising edge!
    s2 = ga.update((palm,), ts_mono=0.45)
    assert s2.triggered is True
    assert s2.instant_privacy_trigger is True

    # Holding palm continuously does NOT re-trigger
    s3 = ga.update((palm,), ts_mono=0.80)
    assert s3.triggered is False

    # Even after dropping and returning during cooldown, blocked
    ga.update((), ts_mono=1.0)
    ga.update((), ts_mono=1.1)
    ga.update((palm,), ts_mono=1.2)
    s_cd = ga.update((palm,), ts_mono=1.7)
    assert s_cd.triggered is False
    assert s_cd.cooldown_remaining_s > 0.0

    # After cooldown expires and hand re-presented -> triggers again
    ga.update((), ts_mono=2.6)
    ga.update((), ts_mono=2.7)
    ga.update((palm,), ts_mono=2.8)
    s_again = ga.update((palm,), ts_mono=3.3)
    assert s_again.triggered is True


def test_negative_hand_gestures_rejected() -> None:
    ga = GestureAnalyzer(GestureConfig(dwell_time_s=0.2))

    # Closed fist
    assert ga.update((make_closed_fist_hand(),), ts_mono=0.0).gesture == GestureType.NONE
    # Upside-down hand
    assert ga.update((make_open_palm_hand(upright=False),), ts_mono=0.5).gesture == GestureType.NONE
    # Tiny background hand
    assert ga.update((make_open_palm_hand(scale=0.30),), ts_mono=1.0).gesture == GestureType.NONE
    # Fingers pressed tightly together
    assert ga.update((make_open_palm_hand(spread=0.35),), ts_mono=1.5).gesture == GestureType.NONE
    # Low confidence hand
    assert ga.update((make_open_palm_hand(confidence=0.30),), ts_mono=2.0).gesture == GestureType.NONE
