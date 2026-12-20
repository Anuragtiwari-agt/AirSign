# AirSign 2.0 — Security & Privacy Audit

**Date:** 2026-12-20  
**Scope:** `src/airsign/risk/`, `tracking/`, `analysis/`, `automation/`, `protection/`, `windows/`, `ui/v2/`

## 1. Automated Security Verification Matrix

| Security Property | Verification Method | Result |
| --- | --- | --- |
| Zero webcam frame persistence | `test_security_zero_media_zero_sockets_safe_overlay_and_no_process_killing` + `AirSignV2Controller.run_privacy_audit()` + workspace file scan | **PASS** — `0` image/video files written |
| Zero unexpected outbound network traffic | `psutil.Process.net_connections(kind="inet")` check during active session | **PASS** — `0` outbound remote sockets |
| Local model integrity | SHA-256 verification via `load_model_buffer(..., verify_checksum=True)` | **PASS** — `3/3` MediaPipe models verified (`blaze_face_short_range.tflite`, `face_landmarker.task`, `hand_landmarker.task`) |
| No unauthorized process termination / hooks / input blocking | Static Python AST audit across all v2 packages for `TerminateProcess`, `BlockInput`, `SetWindowsHookExW`, `SetWindowsHookExA` | **PASS** — `0` matches |
| No credential or window-title collection | `AppGuardEvent` omits `window_title` by design (`test_app_guard_evaluation_and_metadata_only_events`); SQLite stores metadata only | **PASS** |
| Safe configuration / corrupt JSON fallback | `test_corrupt_automation_config_falls_back_safely`, `ConfigValidationError` bounds checks | **PASS** |
| Explicit Windows auto-lock opt-in | Double-gate in `AutomationController` + `RiskEngineV2` + `LockController`; defaults `False` | **PASS** |
| Safe shutdown & overlay recovery | `ShutdownCoordinator` LIFO hooks, `OverlayManagerV2.emergency_dismiss()`, `test_multi_monitor_overlay_and_app_guard_orchestration` | **PASS** — `0` errors |
| Restart lockout prevention | `RiskEngineV2.restore_state()` never restores `manual_latch` across restarts | **PASS** |

## 2. Documented Platform Limitations (Honest Disclosure)

- **Secure Desktop Isolation:** User-mode apps cannot draw over UAC consent prompts, Windows Lock Screen, or `Ctrl+Alt+Del`.
- **Exclusive-Fullscreen Surfaces:** DirectX/Vulkan exclusive-fullscreen apps and hardware DRM video overlays may render above topmost Qt windows.
- **No Universal Third-Party App Blur/Pause API:** App Guard adjusts AirSign's own overlay/dimming sensitivity and never modifies other processes.
- **Binary Code Signing:** Release EXE signing (EV/OV Authenticode) is still pending before public third-party distribution.
