"""Open-palm stop gesture recognizer with persistence dwell, dropout tolerance, and debounce."""

from __future__ import annotations

import math

from airsign.core.config import GestureConfig
from airsign.core.enums import GestureType
from airsign.core.events import GestureSignal, Point3D, RawHandDetection


def _dist2d(a: Point3D, b: Point3D) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _angle_deg(a: Point3D, b: Point3D, c: Point3D) -> float:
    """Angle ABC in degrees (at vertex b) using 2D image coordinates."""
    v1x, v1y = a.x - b.x, a.y - b.y
    v2x, v2y = c.x - b.x, c.y - b.y
    n1 = math.hypot(v1x, v1y)
    n2 = math.hypot(v2x, v2y)
    if n1 < 1e-6 or n2 < 1e-6:
        return 0.0
    cos_t = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (n1 * n2)))
    return math.degrees(math.acos(cos_t))


class GestureAnalyzer:
    """Recognizes deliberate upright Open-Palm gesture for instant privacy activation."""

    # MediaPipe Hand Landmarker indices: (mcp, pip, tip) for 4 non-thumb fingers
    _FINGERS = (
        (5, 6, 8),     # Index
        (9, 10, 12),   # Middle
        (13, 14, 16),  # Ring
        (17, 18, 20),  # Pinky
    )

    def __init__(self, config: GestureConfig) -> None:
        self._cfg = config
        self._dwell_start_ts: float | None = None
        self._dropout_count: int = 0
        self._cooldown_until_ts: float = 0.0
        self._armed: bool = True  # Edge-trigger: must drop palm before re-triggering

    def update_config(self, config: GestureConfig) -> None:
        self._cfg = config

    def reset(self) -> None:
        self._dwell_start_ts = None
        self._dropout_count = 0
        self._cooldown_until_ts = 0.0
        self._armed = True

    def _evaluate_open_palm(self, hand: RawHandDetection) -> tuple[bool, float, str]:
        lm = hand.landmarks
        if len(lm) < 21:
            return False, 0.0, "incomplete_landmarks"
        if hand.confidence < self._cfg.min_hand_confidence:
            return False, 0.0, "low_confidence"

        wrist = lm[0]
        middle_mcp = lm[9]
        palm_size = _dist2d(wrist, middle_mcp)
        if palm_size < self._cfg.min_palm_ratio:
            return False, 0.0, "hand_too_small"

        # Upright stop orientation: middle MCP must sit clearly above wrist in image space
        if middle_mcp.y >= wrist.y - 0.03:
            return False, 0.0, "not_upright"

        # Check all 4 fingers extended
        extended_count = 0
        angle_scores: list[float] = []
        for mcp_i, pip_i, tip_i in self._FINGERS:
            dist_tip = _dist2d(wrist, lm[tip_i])
            dist_pip = _dist2d(wrist, lm[pip_i])
            ang = _angle_deg(lm[mcp_i], lm[pip_i], lm[tip_i])
            if dist_tip > 1.12 * dist_pip and ang >= self._cfg.finger_angle_deg:
                extended_count += 1
                angle_scores.append(min(1.0, (ang - 110.0) / 70.0))
        if extended_count < 4:
            return False, extended_count * 0.15, f"fingers_extended={extended_count}/4"

        # Check thumb extended away from index MCP
        thumb_tip, thumb_ip, thumb_mcp, thumb_cmc = lm[4], lm[3], lm[2], lm[1]
        index_mcp, pinky_mcp = lm[5], lm[17]
        thumb_spread = _dist2d(thumb_tip, index_mcp) / max(palm_size, 1e-6)
        thumb_reach = _dist2d(thumb_tip, pinky_mcp) >= 1.10 * _dist2d(thumb_ip, pinky_mcp)
        thumb_ang = _angle_deg(thumb_cmc, thumb_mcp, thumb_tip)
        if not (thumb_spread >= 0.55 and (thumb_reach or thumb_ang >= 135.0)):
            return False, 0.65, "thumb_folded"

        # Fingertip spread guard prevents casual closed-hand waving or flat resting hand
        tip_gaps = [
            _dist2d(lm[8], lm[12]),
            _dist2d(lm[12], lm[16]),
            _dist2d(lm[16], lm[20]),
        ]
        mean_gap_ratio = (sum(tip_gaps) / 3.0) / max(palm_size, 1e-6)
        if mean_gap_ratio < self._cfg.min_spread_ratio:
            return False, 0.72, "fingers_not_spread"

        mean_ang_score = sum(angle_scores) / max(len(angle_scores), 1)
        conf = min(1.0, 0.55 * hand.confidence + 0.30 * mean_ang_score + 0.15 * min(1.0, mean_gap_ratio / 0.40))
        return True, conf, "open_palm"

    def update(self, hands: tuple[RawHandDetection, ...], ts_mono: float) -> GestureSignal:
        if not self._cfg.enabled:
            return GestureSignal(
                ts_mono=ts_mono,
                hand_present=False,
                gesture=GestureType.NONE,
                confidence=0.0,
                dwell_progress=0.0,
                triggered=False,
                instant_privacy_trigger=False,
                cooldown_remaining_s=0.0,
                reason="disabled",
            )

        cooldown_remaining = max(0.0, self._cooldown_until_ts - ts_mono)
        hand_present = len(hands) > 0

        best_match = False
        best_conf = 0.0
        best_reason = "no_hand"
        for hand in hands:
            matched, conf, reason = self._evaluate_open_palm(hand)
            if conf >= best_conf:
                best_conf = conf
                best_reason = reason
            if matched:
                best_match = True
                best_conf = conf
                best_reason = reason
                break

        if best_match:
            self._dropout_count = 0
            if self._dwell_start_ts is None:
                self._dwell_start_ts = ts_mono
            elapsed = max(0.0, ts_mono - self._dwell_start_ts)
            progress = min(1.0, elapsed / max(self._cfg.dwell_time_s, 1e-6))

            triggered = False
            if progress >= 1.0 and self._armed and cooldown_remaining <= 0.0:
                triggered = True
                self._armed = False
                self._cooldown_until_ts = ts_mono + self._cfg.cooldown_s
                cooldown_remaining = self._cfg.cooldown_s

            return GestureSignal(
                ts_mono=ts_mono,
                hand_present=True,
                gesture=GestureType.OPEN_PALM,
                confidence=best_conf,
                dwell_progress=progress,
                triggered=triggered,
                instant_privacy_trigger=triggered,
                cooldown_remaining_s=cooldown_remaining,
                reason=best_reason,
            )

        # Allow brief dropout tolerance before cancelling dwell timer
        self._dropout_count += 1
        if self._dwell_start_ts is not None and self._dropout_count <= self._cfg.dropout_tolerance_frames:
            elapsed = max(0.0, ts_mono - self._dwell_start_ts)
            progress = min(1.0, elapsed / max(self._cfg.dwell_time_s, 1e-6))
            return GestureSignal(
                ts_mono=ts_mono,
                hand_present=hand_present,
                gesture=GestureType.NONE,
                confidence=best_conf,
                dwell_progress=progress,
                triggered=False,
                instant_privacy_trigger=False,
                cooldown_remaining_s=cooldown_remaining,
                reason=f"dropout_grace({best_reason})",
            )

        # Fully dropped -> reset dwell & re-arm edge trigger
        self._dwell_start_ts = None
        self._armed = True
        return GestureSignal(
            ts_mono=ts_mono,
            hand_present=hand_present,
            gesture=GestureType.NONE,
            confidence=best_conf,
            dwell_progress=0.0,
            triggered=False,
            instant_privacy_trigger=False,
            cooldown_remaining_s=cooldown_remaining,
            reason=best_reason,
        )
