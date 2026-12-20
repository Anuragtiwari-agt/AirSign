"""AirSign 2.0 calibration helper wrapping CalibrationWorkflow with baseline metadata.

Establishes primary user spatial anchor, neutral head pose, eye/iris landmarks,
camera alignment score, and lighting/contrast baseline. Supports recalibration
at any time and persists numeric geometry only (never webcam frames).
"""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from airsign.core.config import CalibrationConfig
from airsign.core.enums import CalibrationStatus, LightingCondition
from airsign.core.events import CalibrationProfile, CalibrationProgress, VisionObservation
from airsign.privacy.calibration import (
    CalibrationWorkflow,
    alignment_hint,
    classify_lighting,
)

__all__ = [
    "CalibrationBaselineV2",
    "CalibrationWorkflowV2",
    "alignment_hint",
    "classify_lighting",
]


@dataclass(frozen=True, slots=True)
class CalibrationBaselineV2:
    """Numeric-only calibration baseline extending CalibrationProfile."""

    profile: CalibrationProfile
    luminance_std_baseline: float = 40.0
    contrast_baseline: float = 80.0
    alignment_score: float = 1.0  # [0.0 .. 1.0]
    alignment_ok: bool = True


class CalibrationWorkflowV2:
    """Wraps CalibrationWorkflow with contrast/alignment scoring and JSON persistence."""

    def __init__(self, config: CalibrationConfig | None = None) -> None:
        self._cfg = config if config is not None else CalibrationConfig()
        self._wf = CalibrationWorkflow(self._cfg)
        self._std_samples: list[float] = []
        self._contrast_samples: list[float] = []
        self._last_baseline: CalibrationBaselineV2 | None = None

    @property
    def status(self) -> CalibrationStatus:
        return self._wf.status

    @property
    def last_profile(self) -> CalibrationProfile | None:
        return self._wf.last_profile

    @property
    def last_baseline(self) -> CalibrationBaselineV2 | None:
        return self._last_baseline

    def start(self, ts_mono: float) -> CalibrationProgress:
        self._std_samples.clear()
        self._contrast_samples.clear()
        self._last_baseline = None
        return self._wf.start(ts_mono)

    def recalibrate(self, ts_mono: float) -> CalibrationProgress:
        """Clear previous baseline and start a fresh calibration pass."""
        return self.start(ts_mono)

    def reset(self) -> None:
        self._std_samples.clear()
        self._contrast_samples.clear()
        self._last_baseline = None
        self._wf.reset()

    def feed(self, obs: VisionObservation, wall_ms: int) -> CalibrationProgress:
        prev_status = self._wf.status
        prog = self._wf.feed(obs, wall_ms)
        if obs.head_pose is not None and len(obs.faces) <= 1 and prog.status in (
            CalibrationStatus.SAMPLING,
            CalibrationStatus.COMPLETED,
        ):
            self._std_samples.append(obs.diagnostics.luminance_std)
            self._contrast_samples.append(obs.diagnostics.contrast_score)

        if prog.status == CalibrationStatus.COMPLETED and prog.profile is not None and prev_status != CalibrationStatus.COMPLETED:
            prof = prog.profile
            dist = math.hypot(prof.camera_alignment_dx, prof.camera_alignment_dy)
            align_score = round(max(0.0, min(1.0, 1.0 - dist / 0.45)), 3)
            align_ok = (
                abs(prof.camera_alignment_dx) <= self._cfg.alignment_offset_warn
                and abs(prof.camera_alignment_dy) <= self._cfg.alignment_offset_warn
            )
            std_med = round(float(statistics.median(self._std_samples)), 1) if self._std_samples else 40.0
            ctr_med = round(float(statistics.median(self._contrast_samples)), 1) if self._contrast_samples else 80.0
            self._last_baseline = CalibrationBaselineV2(
                profile=prof,
                luminance_std_baseline=std_med,
                contrast_baseline=ctr_med,
                alignment_score=align_score,
                alignment_ok=align_ok,
            )
        return prog

    @staticmethod
    def save_baseline_json(baseline: CalibrationBaselineV2, path: Path) -> None:
        """Persist numeric-only baseline (zero images/frames)."""
        prof_dict = asdict(baseline.profile)
        prof_dict["lighting_condition"] = baseline.profile.lighting_condition.value
        payload = {
            "schema_version": 2,
            "profile": prof_dict,
            "luminance_std_baseline": baseline.luminance_std_baseline,
            "contrast_baseline": baseline.contrast_baseline,
            "alignment_score": baseline.alignment_score,
            "alignment_ok": baseline.alignment_ok,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def load_baseline_json(path: Path) -> CalibrationBaselineV2:
        data = json.loads(path.read_text(encoding="utf-8"))
        p = dict(data["profile"])
        p["lighting_condition"] = LightingCondition(p.get("lighting_condition", "OPTIMAL"))
        return CalibrationBaselineV2(
            profile=CalibrationProfile(**p),
            luminance_std_baseline=float(data.get("luminance_std_baseline", 40.0)),
            contrast_baseline=float(data.get("contrast_baseline", 80.0)),
            alignment_score=float(data.get("alignment_score", 1.0)),
            alignment_ok=bool(data.get("alignment_ok", True)),
        )
