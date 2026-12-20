"""Lightweight frame quality, obstruction, lighting & freeze detector (~0.08 ms CPU)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from airsign.core.config import CameraConfig
from airsign.core.enums import FrameQuality
from airsign.core.events import FrameDiagnostics


@dataclass(frozen=True, slots=True)
class EnvironmentHealth:
    """Temporal camera & environment health snapshot."""

    diagnostics: FrameDiagnostics
    is_obstructed: bool
    is_frozen: bool
    obstructed_duration_s: float
    frozen_duration_s: float
    quality_score: float  # [0.0 .. 1.0]
    warning: str = ""


def analyze_frame_quality(frame_bgr: Any, cfg: CameraConfig) -> FrameDiagnostics:
    """Compute luminance, spread, and obstruction indicators on a tiny 64x48 thumbnail."""
    h, w = frame_bgr.shape[:2]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    thumb = cv2.resize(gray, (64, 48), interpolation=cv2.INTER_AREA)

    mean_lum = float(np.mean(thumb))
    std_lum = float(np.std(thumb))
    p5, p95 = np.percentile(thumb, (5, 95))
    contrast = float(p95 - p5)

    if mean_lum < cfg.dark_luminance_threshold:
        quality = FrameQuality.DARK_OR_COVERED
    elif mean_lum > cfg.bright_luminance_threshold:
        quality = FrameQuality.OVEREXPOSED
    elif std_lum < cfg.flat_std_threshold:
        quality = FrameQuality.FLAT_SIGNAL
    elif contrast < 28.0:
        quality = FrameQuality.LOW_CONTRAST
    else:
        quality = FrameQuality.OK

    return FrameDiagnostics(
        width=w,
        height=h,
        mean_luminance=round(mean_lum, 1),
        luminance_std=round(std_lum, 1),
        contrast_score=round(contrast, 1),
        quality=quality,
    )


class EnvironmentMonitor:
    """Tracks temporal camera obstruction, lighting quality, and frozen-frame stalls."""

    def __init__(
        self,
        cfg: CameraConfig | None = None,
        *,
        obstruction_timeout_s: float = 2.0,
        freeze_timeout_s: float = 2.5,
        freeze_mad_threshold: float = 0.35,
    ) -> None:
        self._cfg = cfg if cfg is not None else CameraConfig()
        self._obstruction_timeout_s = obstruction_timeout_s
        self._freeze_timeout_s = freeze_timeout_s
        self._freeze_mad_threshold = freeze_mad_threshold
        self._prev_thumb: np.ndarray | None = None
        self._obstructed_since: float | None = None
        self._frozen_since: float | None = None

    def reset(self) -> None:
        self._prev_thumb = None
        self._obstructed_since = None
        self._frozen_since = None

    def update(self, frame_bgr: Any, ts_mono: float) -> EnvironmentHealth:
        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        thumb = cv2.resize(gray, (64, 48), interpolation=cv2.INTER_AREA)

        mean_lum = float(np.mean(thumb))
        std_lum = float(np.std(thumb))
        p5, p95 = np.percentile(thumb, (5, 95))
        contrast = float(p95 - p5)

        # Freeze detection via Mean Absolute Difference (MAD) on tiny thumbnail
        frozen_dur = 0.0
        is_frozen = False
        if self._prev_thumb is not None and self._prev_thumb.shape == thumb.shape:
            mad = float(np.mean(np.abs(thumb.astype(np.float32) - self._prev_thumb.astype(np.float32))))
            if mad <= self._freeze_mad_threshold:
                if self._frozen_since is None:
                    self._frozen_since = ts_mono
                frozen_dur = max(0.0, ts_mono - self._frozen_since)
                is_frozen = frozen_dur >= self._freeze_timeout_s
            else:
                self._frozen_since = None
        self._prev_thumb = thumb

        # Lighting / obstruction classification (priority preserves BUG-007 fix!)
        if mean_lum < self._cfg.dark_luminance_threshold:
            quality = FrameQuality.DARK_OR_COVERED
        elif mean_lum > self._cfg.bright_luminance_threshold:
            quality = FrameQuality.OVEREXPOSED
        elif std_lum < self._cfg.flat_std_threshold:
            quality = FrameQuality.FLAT_SIGNAL
        elif is_frozen:
            quality = FrameQuality.FROZEN
        elif contrast < 28.0:
            quality = FrameQuality.LOW_CONTRAST
        else:
            quality = FrameQuality.OK

        # Obstruction persistence timer
        if quality in (FrameQuality.DARK_OR_COVERED, FrameQuality.FLAT_SIGNAL):
            if self._obstructed_since is None:
                self._obstructed_since = ts_mono
            obs_dur = max(0.0, ts_mono - self._obstructed_since)
            is_obstructed = obs_dur >= self._obstruction_timeout_s
        else:
            self._obstructed_since = None
            obs_dur = 0.0
            is_obstructed = False

        # Composite quality score [0..1]
        if is_obstructed or is_frozen:
            q_score = 0.05
        elif quality == FrameQuality.OVEREXPOSED:
            q_score = 0.25
        elif quality == FrameQuality.LOW_CONTRAST:
            q_score = 0.55
        else:
            lum_dist = abs(mean_lum - 128.0) / 128.0
            q_score = max(0.4, min(1.0, 1.0 - 0.35 * lum_dist))

        warning = ""
        if is_obstructed:
            warning = "Camera appears covered or extremely dark"
        elif is_frozen:
            warning = "Camera video feed appears frozen"
        elif quality == FrameQuality.OVEREXPOSED:
            warning = "Scene is severely overexposed / backlit"
        elif quality == FrameQuality.LOW_CONTRAST:
            warning = "Low image contrast — detection reliability reduced"

        diag = FrameDiagnostics(
            width=w,
            height=h,
            mean_luminance=round(mean_lum, 1),
            luminance_std=round(std_lum, 1),
            contrast_score=round(contrast, 1),
            quality=quality,
        )
        return EnvironmentHealth(
            diagnostics=diag,
            is_obstructed=is_obstructed,
            is_frozen=is_frozen,
            obstructed_duration_s=round(obs_dur, 2),
            frozen_duration_s=round(frozen_dur, 2),
            quality_score=round(q_score, 3),
            warning=warning,
        )
