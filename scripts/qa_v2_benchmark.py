"""AirSign 2.0 real hardware performance benchmark (CPU, RAM, latency, FPS, UI switch time)."""

from __future__ import annotations

import json
import os
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import psutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.analysis.attention_analyzer import AttentionAnalyzer
from airsign.analysis.gesture_recognizer_v2 import GestureConfigV2, GestureRecognizerV2
from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.config import CameraConfig, VisionConfig
from airsign.core.enums import FrameQuality
from airsign.core.events import FrameDiagnostics
from airsign.risk.risk_engine import RiskEngineV2, RiskSignalInputV2
from airsign.tracking.face_tracker_v2 import FaceTrackerV2
from airsign.ui.v2.main_window_v2 import AirSignV2MainWindow
from airsign.vision.frame_quality import EnvironmentMonitor
from airsign.vision.pipeline import VisionPipeline


def _synth_frame(w: int, h: int, seed: int) -> np.ndarray:
    y, x = np.mgrid[0:h, 0:w]
    pat = ((x + seed * 3) // 24 + (y + seed * 2) // 24) % 2
    img = np.where(pat == 0, 85, 175)
    return img[..., None].repeat(3, axis=2).astype(np.uint8)


def main() -> int:
    proc = psutil.Process(os.getpid())
    n_cpu = max(1, psutil.cpu_count(logical=True) or 1)
    report: dict = {
        "hardware": {
            "logical_cpus": n_cpu,
            "physical_cpus": psutil.cpu_count(logical=False) or 1,
            "total_ram_gb": round(psutil.virtual_memory().total / (1024**3), 2),
        },
        "benchmarks": [],
    }

    # 1. Cold UI + Controller startup & 13-page switch responsiveness
    app = QApplication.instance() or QApplication([])
    t0 = time.perf_counter()
    with TemporaryDirectory() as td:
        ctrl = AirSignV2Controller(data_dir=Path(td), enable_vision=False, enable_hotkeys=False)
        win = AirSignV2MainWindow(ctrl)
        win.show()
        app.processEvents()
        startup_ms = (time.perf_counter() - t0) * 1000.0

        # Idle CPU & RAM (2s sample)
        proc.cpu_percent(interval=None)
        time.sleep(1.5)
        app.processEvents()
        idle_cpu = proc.cpu_percent(interval=None) / n_cpu
        idle_ram_mb = proc.memory_info().rss / (1024 * 1024)

        # Page navigation timings across all 13 views
        nav_ms: list[float] = []
        for k in win.page_keys:
            tn = time.perf_counter()
            win.navigate_to(k)
            app.processEvents()
            nav_ms.append((time.perf_counter() - tn) * 1000.0)

        # End-to-end Risk -> Decision latency (100 iterations)
        re = RiskEngineV2()
        e2e_us: list[float] = []
        for i in range(100):
            ts = time.perf_counter()
            re.evaluate(RiskSignalInputV2(ts_mono=i * 0.1, additional_face_count=1, face_confidence=0.9))
            e2e_us.append((time.perf_counter() - ts) * 1e6)

        win._force_quit = True
        win.close()
        app.processEvents()

    report["ui"] = {
        "startup_ms": round(startup_ms, 1),
        "idle_cpu_pct": round(idle_cpu, 2),
        "idle_ram_mb": round(idle_ram_mb, 1),
        "page_switch_avg_ms": round(statistics.mean(nav_ms), 2),
        "page_switch_max_ms": round(max(nav_ms), 2),
        "risk_eval_p50_us": round(statistics.median(e2e_us), 1),
        "risk_eval_p95_us": round(sorted(e2e_us)[94], 1),
    }

    # 2. Multi-resolution CPU MediaPipe pipeline latency (synthetic frames, real CPU models)
    configs = [
        ("480x360@10", 480, 360, 10),
        ("640x480@15", 640, 480, 15),
        ("1280x720@15", 1280, 720, 15),
    ]
    for label, w, h, fps in configs:
        cfg = VisionConfig(camera=CameraConfig(width=w, height=h, target_fps=fps))
        pipe = VisionPipeline(cfg, enable_face=True, enable_landmarker=True, enable_hands=True)
        env = EnvironmentMonitor(cfg.camera)
        tracker = FaceTrackerV2(cfg.face)
        att = AttentionAnalyzer(cfg.gaze)
        gest = GestureRecognizerV2(GestureConfigV2())

        lat_ms: list[float] = []
        proc.cpu_percent(interval=None)
        t_start = time.perf_counter()
        n_frames = 18
        for i in range(n_frames):
            frame = _synth_frame(w, h, i)
            ts = i / float(fps)
            t_f = time.perf_counter()
            health = env.update(frame, ts)
            diag = FrameDiagnostics(w, h, health.diagnostics.mean_luminance, health.diagnostics.luminance_std, health.diagnostics.contrast_score, FrameQuality.OK)
            obs = pipe.process_frame(seq=i, ts_mono=ts, frame_bgr=frame, diagnostics=diag, force_all=True)
            tracker.update(obs.faces, ts)
            att.update(ts_mono=ts, primary_face_present=bool(obs.faces), head_pose=obs.head_pose, eye_metrics=obs.eye_metrics, frame_quality=health.diagnostics.quality)
            gest.update(obs.hands, ts)
            lat_ms.append((time.perf_counter() - t_f) * 1000.0)
        elapsed = time.perf_counter() - t_start
        cpu_pct = proc.cpu_percent(interval=None) / n_cpu
        ram_mb = proc.memory_info().rss / (1024 * 1024)
        pipe.close()

        lat_sorted = sorted(lat_ms)
        report["benchmarks"].append(
            {
                "config": label,
                "frames": n_frames,
                "cpu_pct": round(cpu_pct, 2),
                "ram_mb": round(ram_mb, 1),
                "p50_ms": round(statistics.median(lat_sorted), 2),
                "p95_ms": round(lat_sorted[int(0.95 * (n_frames - 1))], 2),
                "max_fps_single_thread": round(n_frames / max(elapsed, 1e-4), 1),
            }
        )

    # 3. Quick real webcam frame-rate check (10 frames) if present
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 15)
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        t_c = time.perf_counter()
        ok_cnt = 0
        for _ in range(10):
            ok, _ = cap.read()
            if ok:
                ok_cnt += 1
        c_elapsed = time.perf_counter() - t_c
        cap.release()
        report["webcam_probe"] = {
            "opened": True,
            "negotiated": f"{actual_w}x{actual_h}",
            "frames_ok": ok_cnt,
            "measured_fps": round(ok_cnt / max(c_elapsed, 1e-4), 1),
        }
    else:
        report["webcam_probe"] = {"opened": False}

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
