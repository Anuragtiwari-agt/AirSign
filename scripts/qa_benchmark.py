"""Phase 5 Real Hardware Performance & Security Verification Script.

Measures:
  - Startup time (VisionPipeline init + frozen AirSign.exe --self-test)
  - Avg & peak CPU %, RSS RAM (MB), inference latency (median/p95 ms), effective FPS
    across 480x360, 640x480, 1280x720 and Eco / Balanced / Performance profiles
  - Static source security scan across src/airsign/
  - Zero-image-file check inside %LOCALAPPDATA%\\AirSign\\
  - Outbound network connection audit on live AirSign.exe
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import psutil

from airsign.core.config import CameraConfig, SchedulerConfig, VisionConfig
from airsign.core.enums import PowerProfile
from airsign.core.paths import get_user_data_dir
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.pipeline import VisionPipeline

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "airsign"


def measure_matrix() -> list[dict[str, object]]:
    proc = psutil.Process(os.getpid())
    n_cpus = max(1, psutil.cpu_count(logical=True) or 1)
    rows: list[dict[str, object]] = []

    configs = [
        (480, 360, PowerProfile.ECO, 10),
        (640, 480, PowerProfile.BALANCED, 15),
        (1280, 720, PowerProfile.BALANCED, 15),
        (640, 480, PowerProfile.PERFORMANCE, 24),
    ]
    for w, h, profile, target_fps in configs:
        cfg = VisionConfig(
            camera=CameraConfig(width=w, height=h, target_fps=target_fps),
            scheduler=SchedulerConfig.for_profile(profile),
        )
        t_init0 = time.perf_counter()
        pipe = VisionPipeline(cfg, verify_checksums=True)
        init_ms = (time.perf_counter() - t_init0) * 1000.0

        frame = np.full((h, w, 3), 128, dtype=np.uint8)
        diag = analyze_frame_quality(frame, cfg.camera)
        latencies: list[float] = []
        cpu_samples: list[float] = []
        proc.cpu_percent(interval=None)
        frames = 25
        t_loop0 = time.perf_counter()
        try:
            for i in range(frames):
                t_f = time.perf_counter()
                ts = t_loop0 + i * (1.0 / target_fps)
                obs = pipe.process_frame(seq=i + 1, ts_mono=ts, frame_bgr=frame, diagnostics=diag)
                latencies.append(obs.inference_ms)
                cpu_samples.append(proc.cpu_percent(interval=None) / n_cpus)
                spent = time.perf_counter() - t_f
                budget = 1.0 / target_fps
                if spent < budget:
                    time.sleep(budget - spent)
            elapsed = time.perf_counter() - t_loop0
            rss_mb = proc.memory_info().rss / (1024 * 1024)
            rows.append({
                "resolution": f"{w}x{h}",
                "profile": profile.value,
                "target_fps": target_fps,
                "init_ms": round(init_ms, 1),
                "median_ms": round(float(np.median(latencies)), 2),
                "p95_ms": round(float(np.percentile(latencies, 95)), 2),
                "effective_fps": round(frames / elapsed, 1),
                "avg_cpu_pct": round(float(np.mean(cpu_samples)), 2),
                "peak_cpu_pct": round(float(np.max(cpu_samples)), 2),
                "rss_mb": round(rss_mb, 1),
            })
        finally:
            pipe.close()
    return rows


def static_security_scan() -> dict[str, list[str]]:
    patterns = {
        "dangerous_exec": r"\b(eval|exec|pickle\.loads|yaml\.load)\s*\(",
        "network_libs": r"\b(import\s+requests|import\s+urllib|import\s+socket|import\s+http\.client|import\s+aiohttp)\b",
        "keylogger_hook": r"\bWH_KEYBOARD_LL\b",
        "screen_scraping": r"\b(BitBlt|PrintWindow|ImageGrab|mss\.mss)\b",
        "shell_true": r"shell\s*=\s*True",
    }
    findings: dict[str, list[str]] = {k: [] for k in patterns}
    for py_file in SRC.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8", errors="ignore")
        rel = str(py_file.relative_to(ROOT))
        for name, pat in patterns.items():
            for m in re.finditer(pat, text):
                line = text[: m.start()].count("\n") + 1
                findings[name].append(f"{rel}:{line}: {m.group(0)}")
    return findings


def check_no_saved_frames() -> list[str]:
    data_dir = get_user_data_dir()
    media_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".mp4", ".avi", ".mkv", ".mov"}
    found = [str(p) for p in data_dir.rglob("*") if p.is_file() and p.suffix.lower() in media_exts]
    return found


def check_exe_startup_and_network() -> dict[str, object]:
    exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "AirSign" / "AirSign.exe"
    if not exe.exists():
        return {"installed_exe": False}
    t0 = time.perf_counter()
    st = subprocess.run([str(exe), "--self-test"], timeout=25, check=False)
    self_test_s = round(time.perf_counter() - t0, 2)

    p = subprocess.Popen([str(exe)])
    time.sleep(4.0)
    try:
        ps_proc = psutil.Process(p.pid)
        rss = round(ps_proc.memory_info().rss / (1024 * 1024), 1)
        conns = [
            f"{c.laddr} -> {c.raddr} ({c.status})"
            for c in ps_proc.net_connections(kind="inet")
        ]
    finally:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()

    return {
        "installed_exe": True,
        "self_test_exit": st.returncode,
        "self_test_s": self_test_s,
        "live_rss_mb": rss,
        "network_connections": conns,
    }


def main() -> int:
    print("=== Running Phase 5 QA Benchmark & Security Verification ===")
    report = {
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 1),
        "performance_matrix": measure_matrix(),
        "static_security": static_security_scan(),
        "saved_media_files": check_no_saved_frames(),
        "exe_audit": check_exe_startup_and_network(),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
