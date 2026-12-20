# AirSign — Security & Privacy Architecture

**Document ID:** AIRSIGN-SEC-001  
**Version:** 1.0.0  
**Status:** Draft for Phase 1 Approval

---

## 1. Privacy-by-Design Principles

AirSign is a privacy tool — its own architecture must meet a higher privacy bar than ordinary desktop utilities:

1. **Zero Data Egress (Air-Gapped Runtime):** AirSign makes **no** HTTP, WebSocket, DNS, telemetry, analytics, crash-report, or auto-update network connections after installation.
2. **Zero Raw Media Persistence:** Webcam frames are never encoded to JPEG/PNG/MP4, never written to disk (not even in `%TEMP%` or crash logs), and never copied to the Windows clipboard.
3. **No Biometric Templates:** Primary-user tracking uses ephemeral spatial bounding-box heuristics (area, centrality, IoU) cleared on shutdown/lock. No facial recognition embeddings or biometric identifiers are ever computed or stored.
4. **Minimal Metadata Retention:** SQLite logs record only abstract telemetry (event type, state, risk score, angles, executable basename). Window *titles* are excluded by default to avoid logging sensitive URLs, emails, or document names.
5. **Least-Privilege Execution:** Runs strictly as a standard Windows user (`asInvoker`). No Administrator elevation, no kernel drivers, no DLL injection, no global keyboard hooks (`WH_KEYBOARD_LL` avoided in favor of documented `RegisterHotKey`).
6. **Model Integrity Verification:** Bundled MediaPipe `.task` files are verified against pinned SHA-256 checksums before loading.
7. **Transparent Indicator Integrity:** Whenever the webcam is active, AirSign allows the hardware LED to stay illuminated normally and clearly shows a green/amber/red status dot in its own UI and system tray.

---

## 2. STRIDE Threat Model (Application Self-Defense)

| Threat Category | Threat Scenario | Risk | Architectural Mitigation |
| --- | --- | --- | --- |
| **Spoofing** | Photo/phone held up to trick AirSign into thinking primary user is present | Medium | Documented limitation (RGB webcam lacks depth/IR liveness); recommend enabling `Extended away lock` or OS Windows Hello lock for high-security needs. |
| **Tampering** | Malicious replacement of `.task` model files or corrupt `config.json` | Medium | Pinned SHA-256 hash verification of `.task` assets on load; strict Pydantic/dataclass schema validation for `config.json` with safe bounds clamping. |
| **Tampering** | SQL injection via Activity History search or crafted filter strings | Low | 100% parameterized SQLite queries (`?` placeholders); zero string interpolation into SQL. |
| **Tampering** | CSV formula injection when opening exported logs in Excel | Low | Neutralize exported cells beginning with `=`, `+`, `-`, `@`, `\t`, `\r` by prefixing `'`. |
| **Repudiation / Blind Spot** | Overlay silently fails to appear or `LockWorkStation` fails | Medium | Log `LOCK_FAILED` / errors locally; keep fullscreen Privacy Overlay visible as fail-safe; alert via tray/toast. |
| **Information Disclosure** | Another person peeks at sensitive text on the Privacy Overlay reason badge | Low | `overlay_show_reason` toggle lets users display a neutral `"Shield Active"` message instead of `"Extra face detected"`. |
| **Information Disclosure** | Screen-sharing app captures AirSign window or sensitive dashboard history | Low | Optional `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` on AirSign windows (Win10 2004+/11); zero desktop screenshots saved for overlay blur. |
| **Information Disclosure** | Crash traceback or debug logs leak usernames or sensitive paths | Low | Redact `%USERPROFILE%` in logs; never log frame bytes, landmark coordinates, or window titles. |
| **Denial of Service** | CPU exhaustion or memory leak from unbounded frame queues | Medium | Bounded `LatestFrameSlot` (size 1), bounded event queue, multi-rate inference scheduler, capped SQLite retention (`100k` rows). |
| **Elevation of Privilege** | Running AirSign elevated lets an attacker hijack Qt/Python paths | Low | Standard user manifest (`asInvoker`); write mutable data only to `%LOCALAPPDATA%\AirSign\` (user-owned ACL); install binaries to read-only directory. |

---

## 3. Data Lifecycle & Exposure Matrix

| Data Type | Created Where | Stored on Disk? | Retention | Exposed Over Network? |
| --- | --- | --- | --- | --- |
| Raw Webcam Frame (BGR/RGB) | `AirSign-Capture` RAM | **Never** | Overwritten in ~40–100 ms | **Never** |
| Face / Hand Landmarks (478 / 21 pts) | `AirSign-Inference` RAM | **Never** | Dropped after single tick | **Never** |
| Derived Angles (`yaw`, `pitch`, `roll`) | `GazeAnalyzer` RAM | Optional aggregate scalar in `metadata_json` on threat event only | `retention_days` (default 30 d) | **Never** |
| Calibration Baseline (3 floats) | Onboarding / Calibration | Yes (`config.json`) | Until recalibrated / reset | **Never** |
| Foreground Process Name (`code.exe`) | `ForegroundAppPort` RAM | Optional basename on threat event | `retention_days` | **Never** |
| Foreground Window Title | **Not read unless title-match enabled** | **Never** | Immediate drop | **Never** |
| Privacy State & Action Events | `PrivacyFSM` | Yes (`airsign.db`) | `retention_days` (user-clearable) | **Never** |

---

## 4. Secure Coding & Packaging Standards

1. **No `eval`, `exec`, `pickle`, or `yaml.load`:** Config uses strict `json.loads` with explicit schema validator.
2. **No Global Keyboard Logging:** AirSign uses `RegisterHotKey` strictly for the 4 configured hotkey combinations — it *cannot* observe normal keystrokes or passwords.
3. **No Hidden Screen Capture:** AirSign does *not* call `BitBlt`, `PrintWindow`, `DXGI Desktop Duplication`, or `pyautogui.screenshot` for overlays (solid frosted navy shield eliminates both leakage and spyware heuristics).
4. **Windows DLL Search Order Safety:** Packaged PyInstaller builds keep standard safe DLL loading flags; do not add writable directories (`%TEMP%`, Desktop) to `PATH` or `sys.path`.
5. **Pinned Dependencies & Vulnerability Checks:** Lock Python dependency versions in `requirements.lock` / `pyproject.toml`; run `pip-audit` during release builds.
6. **Code Signing Readiness:** Document future Authenticode signing step (OV/EV certificate) for Windows SmartScreen trust prior to public distribution.
7. **Config Directory ACL:** `%LOCALAPPDATA%\AirSign\` inherits standard Windows per-user ACL (inaccessible to other non-admin local accounts).

---

## 5. Honest Security Limitations (User Disclosure)

AirSign is a **visual shoulder-surfing defense & convenience lock**, NOT a substitute for:
- Windows Hello / strong account passwords / BitLocker full-disk encryption.
- Hardware webcam privacy shutters and physical privacy-screen filters (3M-style polarized filters).
- Proper screen locking when walking away in high-trust-critical environments (`Win + L`).
- Protection against **Secure Desktop** (UAC prompts, Ctrl+Alt+Del) or **exclusive-fullscreen** DirectX/Vulkan surfaces.
- Detection of **behind-camera / over-the-shoulder viewers outside the webcam's field of view** (typical laptop FOV is ~65°–78° horizontal; someone standing sharply to the side at close range may be outside frame).
- **2D Spoofing Resistance:** Standard RGB webcams cannot reliably distinguish a real face from a high-resolution photo/video replay.

---

## 6. Incident Response & Local Audit Verification

Users can independently verify AirSign's privacy claims:
1. Block `AirSign.exe` outbound traffic completely in **Windows Defender Firewall** — every feature continues operating identically.
2. Inspect `%LOCALAPPDATA%\AirSign\` — contains only `config.json` (human-readable), `airsign.db` (standard SQLite inspectable with any viewer), and rotating text logs.
3. Use Windows Resource Monitor / Task Manager to confirm zero outbound network activity and inspect camera access history in **Windows Settings → Privacy & security → Camera**.
