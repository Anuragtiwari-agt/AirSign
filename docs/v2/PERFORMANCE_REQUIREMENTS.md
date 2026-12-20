# AirSign 2.0 — Performance Requirements & Measured Baselines

**Document ID:** AS2-PRF-001  
**Version:** 2.0.0-draft  
**Baseline Hardware:** Windows 11 x64 (`10.0.26300`), 12 logical / 10 physical CPUs, 15.7 GB RAM, CPU-only

---

## 1. Grounded Budgets (Anchored on Real `v1.0.0` Measurements)

| Metric | `v1.0.0` Measured Baseline | `v2.0` Target Budget | Enforcement |
| --- | --- | --- | --- |
| **Eco CPU (`480×360 @ 10 fps`)** | `0.71%` avg / `4.2%` peak | **`≤ 4%` avg** | `qa_benchmark.py` |
| **Balanced CPU (`640×480 @ 15 fps`)** | `2.10%` avg / `17.4%` peak | **`≤ 8%` avg** | `qa_benchmark.py` |
| **Performance CPU (`640×480 @ 24 fps`)** | `3.32%` avg / `11.1%` peak | **`≤ 12%` avg** | `qa_benchmark.py` |
| **Median / p95 Inference (`640×480` Balanced)** | `6.68 ms` / `28.69 ms` | **`≤ 15 ms` / `≤ 40 ms`** | `qa_benchmark.py` |
| **Headless Pipeline RSS** | `207.6 MB` | **`≤ 250 MB`** | `psutil` |
| **Full Desktop GUI RSS (Qt6 + MP + `matplotlib`)** | `383.9 MB` | **`≤ 420 MB`** | 2-hr soak test (`≤ +15 MB` drift) |
| **Startup (`--self-test` / cold)** | `3.59 s` | **`≤ 4.0 s`** | Release gate |
| **Hotkey → Overlay Paint Latency** | `< 100 ms` | **`≤ 100 ms` p95** | Integration timer |
| **Extra-Face Confirm → Overlay** | `~350 ms` post-persist | **`≤ 450 ms` p95** | Timestamped synthetic test |
| **UI Event-Loop Frame Budget** | Non-blocking | **`< 16 ms`** | `MainThread` watchdog |
| **Performance Chart Paint** | New in `v2.0` | **`< 2 ms` @ `1 Hz`** | `QPainter` timing |

---

## 2. Resource Optimization Architecture
1. **Single-Thread Multi-Rate Scheduler:** Runs `FaceDetector`, `FaceLandmarker`, and `HandLandmarker` on independent cadences (avoids thread oversubscription).
2. **Gated Live Preview:** Zero RGB copies and zero `QPixmap` uploads when user leaves Live Monitor, clicks **Hide Preview**, or minimizes to taskbar/tray.
3. **Idle / Locked Short-Circuit:** `LOCKED` and `Meeting-Excluded` modes pause capture completely (webcam LED off, `~0%` CPU).
4. **Protected-State Throttling:** Skips `FaceLandmarker` and `HandLandmarker` during `PROTECTION_ACTIVE` unless an unlock gesture (`Thumbs Up`) is enabled.
5. **Re-ID On-Demand Only:** Optional P2 local re-ID runs exclusively during track re-acquisition after loss — never per frame.
6. **Lightweight Native Charts:** Custom `QPainter` widgets avoid embedding `matplotlib` or `QtWebEngine` inside UI tabs.
7. **SQLite WAL Batching:** Flushes telemetry/events asynchronously every `0.5–1.0 s` (`perf_samples` written once per `30 s`).
