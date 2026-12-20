# AirSign — Phase 5 Security & Privacy Audit

**Document ID:** AIRSIGN-QA-SEC-001  
**Date:** 2026-12-20  
**Audited Target:** `src/airsign/` + installed `AirSign.exe` (`v0.4.2`) + `%LOCALAPPDATA%\AirSign\`

---

## 1. Security Verification Matrix

| Check | Method | Result | Evidence |
| --- | --- | --- | --- |
| **No webcam frame storage** | Recursive media-extension scan of `%LOCALAPPDATA%\AirSign\` + code audit | **PASS** | `saved_media_files: []` (0 `.jpg/.png/.mp4/.avi/.mkv/.mov` files); config serializer test confirms zero image/embedding fields |
| **No unauthorized network requests** | Static import scan + live `psutil.Process.net_connections()` on `AirSign.exe` | **PASS** | `network_libs: []`; `network_connections: []` (zero outbound sockets) |
| **No unnecessary telemetry / analytics** | Static scan & architecture review | **PASS** | Zero telemetry SDKs, crash-reporting endpoints, or auto-update beacons |
| **No dangerous dynamic execution** | Regex scan across `src/airsign/` | **PASS** | Zero Python `eval()`/`exec()`/`pickle.loads`/`yaml.load`/`shell=True` *(only Qt `app.exec()` and `menu.exec()` matched the regex)* |
| **No global keylogger hooks** | Static scan of `src/airsign/` | **PASS** | Uses documented `user32.RegisterHotKey` (`MOD_NOREPEAT`); match in `hotkeys.py:3` is a docstring stating hooks are *never* used |
| **No hidden desktop screen scraping** | Static scan of `src/airsign/` | **PASS** | `screen_scraping: []` (overlay is an opaque frosted navy shield, zero `BitBlt`/`PrintWindow`/`ImageGrab`) |
| **SQL injection protection** | Automated test with `' OR '1'='1'; DROP TABLE activity_events; --` | **PASS** | 100% parameterized queries; returned `[]`, table intact |
| **CSV formula-injection protection** | Automated test with `=SUM(A1:A2) palm` | **PASS** | Escaped with leading single quote `'` |
| **Model integrity (SHA-256)** | Automated 1-byte tamper test | **PASS** | Raises `ModelIntegrityError` and refuses to load tampered `.task`/`.tflite` |
| **Tampered config safety** | Automated negative/extreme values test (`BUG-006`) | **PASS (fixed in source)** | Bounds clamped safely in `ConfigStore` (`allow_auto_os_lock` defaults `False`) |
| **Safe overlay recovery & no input trap** | Unit + offscreen Qt integration test | **PASS** | Recover button, recovery hotkey (`Ctrl+Alt+Shift+D`), unlatched `ESC`, and OS teardown on process kill |
| **Least-privilege Windows execution** | API & manifest audit | **PASS** | Runs as standard user (`asInvoker`), uses `PROCESS_QUERY_LIMITED_INFORMATION` only, `HKCU` startup key only |
| **Proper camera resource release** | `CaptureWorker` stop & disconnect tests + `WTS` session lock fix (`BUG-004`) | **PASS** | Releases `VideoCapture` cleanly on stop, disconnect, and `Win + L` (after rebuild) |

---

## 2. Static Scan Raw Matches (Reviewed & Cleared)

| Pattern | Raw Match | Classification |
| --- | --- | --- |
| `dangerous_exec` | `src\airsign\__main__.py:60: exec(` | **Benign false positive** (`QApplication.exec()`) |
| `dangerous_exec` | `src\airsign\ui\main_window.py:305: exec(` | **Benign false positive** (`QMenu.exec()`) |
| `keylogger_hook` | `src\airsign\windows\hotkeys.py:3: WH_KEYBOARD_LL` | **Benign false positive** (docstring note saying AirSign avoids it) |
| `network_libs` | *(none)* | Clean |
| `screen_scraping` | *(none)* | Clean |
| `shell_true` | *(none)* | Clean |

---

## 3. Remaining Security Considerations (Informational)
1. **Unsigned Executable:** `AirSign.exe` is not yet Authenticode-signed, so Windows SmartScreen may show an "Unknown Publisher" prompt if distributed to other PCs.
2. **2D RGB Spoofing Limit:** Standard RGB webcams lack IR/depth liveness detection; a high-res photo could spoof face presence. Users handling high-sensitivity data should pair AirSign with Windows Hello + `Win + L`.
3. **Secure Desktop / Exclusive Fullscreen:** User-mode Qt overlays cannot cover UAC prompts, the Windows Lock Screen, or exclusive-fullscreen DirectX/Vulkan apps.
