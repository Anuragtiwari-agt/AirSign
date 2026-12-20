"""AirSign 2.0 5-gesture landmark recognizer with dwell validation & cooldowns.

Supports:
  - OPEN_PALM    : upright 4 fingers + thumb extended & spread
  - TWO_FINGERS  : upright index + middle extended, ring + pinky curled (peace/V)
  - THUMBS_UP    : thumb pointing clearly upward, all 4 fingers curled
  - CLOSED_FIST  : all 4 fingers curled tightly, thumb folded across/down
  - HAND_WAVE    : upright open hand with oscillating horizontal wrist motion
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from airsign.core.enums import GestureType
from airsign.core.events import Point3D, RawHandDetection

_ALL_SUPPORTED_GESTURES = frozenset(
    {
        GestureType.OPEN_PALM,
        GestureType.TWO_FINGERS,
        GestureType.THUMBS_UP,
        GestureType.CLOSED_FIST,
        GestureType.HAND_WAVE,
    }
)


def _dist2d(a: Point3D, b: Point3D) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _angle_deg(a: Point3D, b: Point3D, c: Point3D) -> float:
    v1x, v1y = a.x - b.x, a.y - b.y
    v2x, v2y = c.x - b.x, c.y - b.y
    n1 = math.hypot(v1x, v1y)
    n2 = math.hypot(v2x, v2y)
    if n1 < 1e-6 or n2 < 1e-6:
        return 0.0
    cos_t = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (n1 * n2)))
    return math.degrees(math.acos(cos_t))


@dataclass(frozen=True, slots=True)
class GestureConfigV2:
    enabled: bool = True
    enabled_gestures: frozenset[GestureType] = field(default_factory=lambda: _ALL_SUPPORTED_GESTURES)
    min_hand_confidence: float = 0.65
    min_palm_ratio: float = 0.085
    finger_angle_deg: float = 142.0
    curled_angle_deg: float = 132.0
    min_spread_ratio: float = 0.20
    dwell_time_s: float = 0.45
    cooldown_s: float = 2.0
    dropout_tolerance_frames: int = 1
    wave_window_s: float = 1.2
    wave_min_delta_x: float = 0.045
    wave_min_reversals: int = 3


@dataclass(frozen=True, slots=True)
class GestureResultV2:
    ts_mono: float
    hand_present: bool
    gesture: GestureType
    confidence: float
    dwell_progress: float  # [0.0 .. 1.0]
    triggered: bool  # True on single rising edge
    cooldown_remaining_s: float
    wave_reversals: int
    reason: str = ""


class GestureRecognizerV2:
    """Landmark-based 5-gesture recognizer with temporal dwell & per-gesture cooldown."""

    _FINGERS = (
        (5, 6, 8),     # Index
        (9, 10, 12),   # Middle
        (13, 14, 16),  # Ring
        (17, 18, 20),  # Pinky
    )

    def __init__(self, config: GestureConfigV2 | None = None) -> None:
        self._cfg = config if config is not None else GestureConfigV2()
        self._candidate: GestureType = GestureType.NONE
        self._dwell_start_ts: float | None = None
        self._dropout_count: int = 0
        self._armed: bool = True
        self._cooldowns: dict[GestureType, float] = {}
        self._wrist_history: deque[tuple[float, float]] = deque()

    def update_config(self, config: GestureConfigV2) -> None:
        self._cfg = config

    def reset(self) -> None:
        self._candidate = GestureType.NONE
        self._dwell_start_ts = None
        self._dropout_count = 0
        self._armed = True
        self._cooldowns.clear()
        self._wrist_history.clear()

    def _finger_states(self, hand: RawHandDetection) -> tuple[list[bool], list[bool], list[float]]:
        lm = hand.landmarks
        wrist = lm[0]
        extended: list[bool] = []
        curled: list[bool] = []
        angles: list[float] = []
        for mcp_i, pip_i, tip_i in self._FINGERS:
            dist_tip = _dist2d(wrist, lm[tip_i])
            dist_pip = _dist2d(wrist, lm[pip_i])
            ang = _angle_deg(lm[mcp_i], lm[pip_i], lm[tip_i])
            angles.append(ang)
            is_ext = dist_tip > 1.12 * dist_pip and ang >= self._cfg.finger_angle_deg
            is_curl = dist_tip <= 1.18 * dist_pip or ang <= self._cfg.curled_angle_deg
            extended.append(is_ext)
            curled.append(is_curl)
        return extended, curled, angles

    def _count_wave_reversals(self, ts_mono: float) -> int:
        cutoff = ts_mono - self._cfg.wave_window_s
        while self._wrist_history and self._wrist_history[0][0] < cutoff:
            self._wrist_history.popleft()
        if len(self._wrist_history) < 3:
            return 0

        reversals = 0
        last_dir = 0
        anchor_x = self._wrist_history[0][1]
        for _, x in self._wrist_history:
            dx = x - anchor_x
            if abs(dx) >= self._cfg.wave_min_delta_x:
                direction = 1 if dx > 0 else -1
                if last_dir != 0 and direction != last_dir:
                    reversals += 1
                last_dir = direction
                anchor_x = x
        return reversals

    def _classify_hand(self, hand: RawHandDetection, ts_mono: float) -> tuple[GestureType, float, int, str]:
        lm = hand.landmarks
        if len(lm) < 21:
            return GestureType.NONE, 0.0, 0, "incomplete_landmarks"
        if hand.confidence < self._cfg.min_hand_confidence:
            return GestureType.NONE, 0.0, 0, "low_confidence"

        wrist = lm[0]
        middle_mcp = lm[9]
        palm_size = _dist2d(wrist, middle_mcp)
        if palm_size < self._cfg.min_palm_ratio:
            return GestureType.NONE, 0.0, 0, "hand_too_small"

        extended, curled, angles = self._finger_states(hand)
        ext_count = sum(extended)
        curl_count = sum(curled)
        upright = middle_mcp.y < wrist.y - 0.03

        thumb_tip, thumb_ip, thumb_mcp, thumb_cmc = lm[4], lm[3], lm[2], lm[1]
        index_mcp, pinky_mcp = lm[5], lm[17]
        thumb_spread = _dist2d(thumb_tip, index_mcp) / max(palm_size, 1e-6)
        thumb_reach = _dist2d(thumb_tip, pinky_mcp) >= 1.10 * _dist2d(thumb_ip, pinky_mcp)
        thumb_ang = _angle_deg(thumb_cmc, thumb_mcp, thumb_tip)
        thumb_extended = thumb_spread >= 0.55 and (thumb_reach or thumb_ang >= 135.0)
        thumb_upward = (thumb_tip.y < thumb_mcp.y - 0.35 * palm_size) and (thumb_tip.y < thumb_ip.y)

        # Update horizontal wrist oscillation buffer whenever hand is upright & mostly open
        wave_reversals = 0
        if upright and ext_count >= 3:
            self._wrist_history.append((ts_mono, wrist.x))
            wave_reversals = self._count_wave_reversals(ts_mono)
        else:
            cutoff = ts_mono - self._cfg.wave_window_s
            while self._wrist_history and self._wrist_history[0][0] < cutoff:
                self._wrist_history.popleft()

        # 1. HAND_WAVE (checked before OPEN_PALM so waving palm doesn't mis-fire OPEN_PALM)
        if (
            GestureType.HAND_WAVE in self._cfg.enabled_gestures
            and upright
            and ext_count >= 3
            and wave_reversals >= self._cfg.wave_min_reversals
        ):
            conf = min(1.0, 0.55 * hand.confidence + 0.45 * min(1.0, wave_reversals / max(self._cfg.wave_min_reversals + 1, 1)))
            return GestureType.HAND_WAVE, conf, wave_reversals, f"hand_wave(rev={wave_reversals})"

        # 2. OPEN_PALM
        if (
            GestureType.OPEN_PALM in self._cfg.enabled_gestures
            and upright
            and ext_count == 4
            and thumb_extended
        ):
            tip_gaps = [
                _dist2d(lm[8], lm[12]),
                _dist2d(lm[12], lm[16]),
                _dist2d(lm[16], lm[20]),
            ]
            mean_gap_ratio = (sum(tip_gaps) / 3.0) / max(palm_size, 1e-6)
            if mean_gap_ratio >= self._cfg.min_spread_ratio:
                mean_ang_s = sum(min(1.0, (a - 110.0) / 70.0) for a in angles) / 4.0
                conf = min(1.0, 0.55 * hand.confidence + 0.30 * mean_ang_s + 0.15 * min(1.0, mean_gap_ratio / 0.40))
                return GestureType.OPEN_PALM, conf, wave_reversals, "open_palm"

        # 3. TWO_FINGERS (Index + Middle extended, Ring + Pinky curled, upright)
        if (
            GestureType.TWO_FINGERS in self._cfg.enabled_gestures
            and upright
            and extended[0]
            and extended[1]
            and not extended[2]
            and not extended[3]
            and curled[2]
            and curled[3]
        ):
            v_gap = _dist2d(lm[8], lm[12]) / max(palm_size, 1e-6)
            if v_gap >= 0.16:
                conf = min(1.0, 0.65 * hand.confidence + 0.35 * min(1.0, v_gap / 0.45))
                return GestureType.TWO_FINGERS, conf, wave_reversals, "two_fingers"

        # 4. THUMBS_UP (Thumb extended upward, 4 non-thumb fingers curled)
        if (
            GestureType.THUMBS_UP in self._cfg.enabled_gestures
            and curl_count == 4
            and ext_count == 0
            and thumb_upward
            and thumb_ang >= 130.0
        ):
            lift = (thumb_mcp.y - thumb_tip.y) / max(palm_size, 1e-6)
            conf = min(1.0, 0.65 * hand.confidence + 0.35 * min(1.0, lift / 0.90))
            return GestureType.THUMBS_UP, conf, wave_reversals, "thumbs_up"

        # 5. CLOSED_FIST (All 4 fingers curled, thumb NOT pointing straight up)
        if (
            GestureType.CLOSED_FIST in self._cfg.enabled_gestures
            and curl_count == 4
            and ext_count == 0
            and not thumb_upward
        ):
            conf = min(1.0, 0.70 * hand.confidence + 0.30 * (1.0 - min(1.0, max(0.0, (max(angles) - 90.0) / 60.0))))
            return GestureType.CLOSED_FIST, conf, wave_reversals, "closed_fist"

        return GestureType.NONE, 0.0, wave_reversals, f"ext={ext_count},curl={curl_count}"

    def update(self, hands: tuple[RawHandDetection, ...], ts_mono: float) -> GestureResultV2:
        if not self._cfg.enabled:
            return GestureResultV2(
                ts_mono=ts_mono,
                hand_present=False,
                gesture=GestureType.NONE,
                confidence=0.0,
                dwell_progress=0.0,
                triggered=False,
                cooldown_remaining_s=0.0,
                wave_reversals=0,
                reason="disabled",
            )

        if not hands:
            self._wrist_history.clear() if (self._wrist_history and (ts_mono - self._wrist_history[-1][0]) > self._cfg.wave_window_s) else None

        detected = GestureType.NONE
        best_conf = 0.0
        best_reversals = 0
        best_reason = "no_hand"
        for hand in hands:
            g, conf, rev, reason = self._classify_hand(hand, ts_mono)
            best_reversals = max(best_reversals, rev)
            if g != GestureType.NONE and conf >= best_conf:
                detected = g
                best_conf = conf
                best_reason = reason
            elif detected == GestureType.NONE:
                best_reason = reason

        if detected != GestureType.NONE:
            self._dropout_count = 0
            if detected != self._candidate:
                self._candidate = detected
                self._dwell_start_ts = ts_mono
                self._armed = True

            # HAND_WAVE oscillation itself serves as temporal validation
            if detected == GestureType.HAND_WAVE:
                progress = 1.0
            else:
                elapsed = max(0.0, ts_mono - (self._dwell_start_ts if self._dwell_start_ts is not None else ts_mono))
                progress = min(1.0, elapsed / max(self._cfg.dwell_time_s, 1e-6))

            cd_until = self._cooldowns.get(detected, 0.0)
            cd_rem = max(0.0, cd_until - ts_mono)
            triggered = False
            if progress >= 1.0 and self._armed and cd_rem <= 0.0:
                triggered = True
                self._armed = False
                self._cooldowns[detected] = ts_mono + self._cfg.cooldown_s
                cd_rem = self._cfg.cooldown_s
                if detected == GestureType.HAND_WAVE:
                    self._wrist_history.clear()

            return GestureResultV2(
                ts_mono=ts_mono,
                hand_present=True,
                gesture=detected,
                confidence=round(best_conf, 3),
                dwell_progress=round(progress, 3),
                triggered=triggered,
                cooldown_remaining_s=round(cd_rem, 2),
                wave_reversals=best_reversals,
                reason=best_reason,
            )

        # Brief dropout grace before clearing dwell & re-arming
        self._dropout_count += 1
        cd_rem = max(0.0, self._cooldowns.get(self._candidate, 0.0) - ts_mono) if self._candidate != GestureType.NONE else 0.0
        if self._candidate != GestureType.NONE and self._dropout_count <= self._cfg.dropout_tolerance_frames:
            if self._candidate == GestureType.HAND_WAVE:
                progress = 0.0
            else:
                elapsed = max(0.0, ts_mono - (self._dwell_start_ts if self._dwell_start_ts is not None else ts_mono))
                progress = min(1.0, elapsed / max(self._cfg.dwell_time_s, 1e-6))
            return GestureResultV2(
                ts_mono=ts_mono,
                hand_present=bool(hands),
                gesture=GestureType.NONE,
                confidence=0.0,
                dwell_progress=round(progress, 3),
                triggered=False,
                cooldown_remaining_s=round(cd_rem, 2),
                wave_reversals=best_reversals,
                reason=f"dropout_grace({best_reason})",
            )

        self._candidate = GestureType.NONE
        self._dwell_start_ts = None
        self._armed = True
        return GestureResultV2(
            ts_mono=ts_mono,
            hand_present=bool(hands),
            gesture=GestureType.NONE,
            confidence=0.0,
            dwell_progress=0.0,
            triggered=False,
            cooldown_remaining_s=0.0,
            wave_reversals=best_reversals,
            reason=best_reason,
        )
