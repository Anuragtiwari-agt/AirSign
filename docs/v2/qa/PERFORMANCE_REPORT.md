# AirSign 2.0 — Performance Report

**Date:** 2026-12-20  
**Script:** `scripts/qa_v2_benchmark.py` (exact unedited output)  
**Hardware:** Windows 11 x64 · 12 logical / 10 physical CPUs · 15.68 GB RAM · HP Wide Vision HD Camera

## 1. UI & Decision-Engine Latency

| Metric | Measured Value | Notes |
| --- | --- | --- |
| Cold Startup (Controller + 13 Pages) | **`746.4 ms`** | Offscreen Qt, `enable_vision=False` |
| Idle Process CPU | **`0.0%`** | 1.5 s sample on idle UI |
| Idle Process RAM (RSS) | **`142.7 MB`** | Python + PySide6 + SQLite |
| 13-Page Navigation Switch (avg) | **`30.93 ms`** | Smooth interactive response |
| 13-Page Navigation Switch (max) | **`74.46 ms`** | First paint of heaviest page |
| Risk Engine Decision Latency (p50) | **`35.8 µs`** | 100 iterations, pure Python |
| Risk Engine Decision Latency (p95) | **`105.3 µs`** | Well under 1 ms budget |

## 2. Multi-Resolution CPU MediaPipe Benchmark (`force_all=True`, 18 Frames Each)

> Note: Benchmark forced **all 3 MediaPipe models** (FaceDetector + FaceLandmarker + HandLandmarker) on every single frame on CPU to represent worst-case stress load. Real multi-rate scheduling (`face=10 Hz`, `landmarker=6 Hz`, `hand=5 Hz`) runs significantly lighter.

| Configuration | CPU % (12-thread normalized) | RAM (RSS) | Latency p50 | Latency p95 | Worst-Case Single-Thread FPS |
| --- | --- | --- | --- | --- | --- |
| `480×360 @ 10 FPS` | **`5.18%`** | **`260.3 MB`** | **`20.26 ms`** | **`62.01 ms`** | **`14.1 FPS`** |
| `640×480 @ 15 FPS` | **`9.97%`** | **`268.1 MB`** | **`23.98 ms`** | **`26.32 ms`** | **`22.5 FPS`** |
| `1280×720 @ 15 FPS` | **`4.54%`** | **`271.8 MB`** | **`109.32 ms`** | **`225.29 ms`** | **`2.0 FPS`** |

## 3. Live Webcam Probe

| Camera | Negotiated | Frames OK | Measured Capture FPS |
| --- | --- | --- | --- |
| `HP Wide Vision HD Camera` (DSHOW) | `640×480` | `10 / 10` | **`21.3 FPS`** |

## 4. Recommendations

- **Keep `640×480 @ 15 FPS` as the Balanced default** (`23.98 ms` p50, `268.1 MB` RSS, comfortable headroom above 15 FPS).
- **Use `480×360 @ 10 FPS` for Eco / battery laptops** (`5.18%` CPU, `20.26 ms` p50).
- **Warn users before selecting `1280×720`** because CPU-only worst-case throughput drops to `2.0 FPS` (`109.32 ms` p50, `225.29 ms` p95).
- **Not yet measured:** 24-hour continuous RAM leak soak test and live dual-monitor GPU-composited desktop overlay latency.
