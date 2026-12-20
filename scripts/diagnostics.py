"""AirSign Phase 2 Diagnostic Utility — Models, Cameras, CPU & Pipeline Smoke Benchmark."""

from __future__ import annotations

import json
import os
import platform
import time

import numpy as np
import psutil

from airsign.core.config import SchedulerConfig, VisionConfig
from airsign.core.enums import PowerProfile
from airsign.vision.camera_discovery import discover_cameras
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.model_loader import list_model_status
from airsign.vision.pipeline import VisionPipeline


def benchmark_synthetic(frames: int = 30) -> dict[str, object]:
    """Benchmark MediaPipe CPU pipeline on synthetic 640x480 frames (no webcam needed)."""
    cfg = VisionConfig()
    proc = psutil.Process(os.getpid())
    results: dict[str, object] = {}

    for profile in (PowerProfile.ECO, PowerProfile.BALANCED, PowerProfile.PERFORMANCE):
        from dataclasses import replace

        p_cfg = replace(cfg, scheduler=SchedulerConfig.for_profile(profile))
        pipe = VisionPipeline(p_cfg)
        frame = np.full((480, 640, 3), 120, dtype=np.uint8)
        diag = analyze_frame_quality(frame, p_cfg.camera)
        latencies: list[float] = []
        proc.cpu_percent(interval=None)
        t_start = time.monotonic()
        try:
            for i in range(frames):
                ts = t_start + i * (1.0 / 15.0)
                obs = pipe.process_frame(seq=i + 1, ts_mono=ts, frame_bgr=frame, diagnostics=diag)
                latencies.append(obs.inference_ms)
            cpu_pct = proc.cpu_percent(interval=None)
            rss_mb = proc.memory_info().rss / (1024 * 1024)
            results[profile.value] = {
                "frames": frames,
                "median_ms": round(float(np.median(latencies)), 2),
                "p95_ms": round(float(np.percentile(latencies, 95)), 2),
                "rss_mb": round(rss_mb, 1),
                "cpu_burst_pct": round(cpu_pct, 1),
            }
        finally:
            pipe.close()
    return results


def main() -> int:
    print("=== AirSign Phase 2 Diagnostics ===")
    print(f"Python:   {platform.python_version()} ({platform.machine()})")
    print(f"Platform: {platform.platform()}")
    print(f"CPUs:     {psutil.cpu_count(logical=True)} logical / {psutil.cpu_count(logical=False)} physical")
    print()

    print("--- Offline MediaPipe Models ---")
    statuses = list_model_status()
    for name, st in statuses.items():
        print(f"  {name:<30} {st}")
    print()

    print("--- Discovered Webcams ---")
    cams = discover_cameras(max_probe=3)
    if not cams:
        print("  (none detected)")
    for c in cams:
        print(f"  [{c.index}] {c.name} ({c.backend})")
    print()

    if all(st in ("VERIFIED", "UNVERIFIED") for st in statuses.values()):
        print("--- Synthetic CPU Pipeline Benchmark (640x480, 30 frames/profile) ---")
        bench = benchmark_synthetic(frames=30)
        print(json.dumps(bench, indent=2))
    else:
        print("--- Benchmark skipped (download missing/corrupt models first) ---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
