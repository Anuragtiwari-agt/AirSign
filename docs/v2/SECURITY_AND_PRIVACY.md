# AirSign 2.0 — Security & Privacy Architecture

**Document ID:** AS2-SEC-001  
**Version:** 2.0.0-draft

---

## 1. Zero-Trust Privacy Guarantees
1. **100% Local CPU Processing:** Zero cloud APIs, zero outbound sockets, zero telemetry/crash-reporting beacons.
2. **No Raw Frame Persistence:** Webcam frames are processed strictly in volatile RAM and discarded immediately; verified by automated **Privacy Center Self-Audit**.
3. **Default Zero-Biometrics:** Default primary-user tracking uses ephemeral spatial bounding-box geometry only.
4. **Opt-In Local Re-ID Safeguards (P2 Only):**
   - Disabled by default; requires explicit informed consent dialog covering GDPR/BIPA biometric implications.
   - Single compact vector encrypted at rest via **Windows DPAPI** (`CryptProtectData`, tied to user account).
   - Never exported, logged, or transmitted; permanently wiped on toggle-off or **Reset Calibration**.
5. **Least Privilege:** Runs strictly as `asInvoker` standard user; writes only to `%LOCALAPPDATA%\AirSign\`.
6. **Model Supply-Chain Integrity:** Pinned SHA-256 checksums verified before loading `.task`/`.tflite` byte buffers.

---

## 2. STRIDE Threat Model (v2.0 Additions)

| Category | Threat | Mitigation |
| --- | --- | --- |
| **Spoofing** | Photo/video replay tricks RGB webcam | Documented limitation; recommend `Idle Protection` + opt-in OS lock + Windows Hello |
| **Tampering** | Crafted `config.json` with extreme thresholds / negative delays | Strict bounds clamping in `ConfigStore` (`BUG-006` invariant) + `.bak` recovery |
| **Tampering** | Replaced `.task`/`.tflite` model asset | SHA-256 check raises `ModelIntegrityError` & enters `DEGRADED_SECURITY` |
| **Tampering** | SQLi in Activity Center or formula injection in CSV export | 100% parameterized queries + leading `'` neutralization on `= + - @ \t \r` |
| **Repudiation** | Silent protection failure (e.g., `LockWorkStation` fails) | Emits `ProtectionFailureEvent`, logs locally, keeps fullscreen overlay active |
| **Info Disclosure** | Observer reads sensitive text on overlay or screen-share captures AirSign | Discretion toggle (`show_reason=False`), optional `WDA_EXCLUDEFROMCAPTURE` on AirSign windows only |
| **Info Disclosure** | `reid.bin` stolen from `%LOCALAPPDATA%` | DPAPI user-bound encryption; useless on another machine/account |
| **DoS / Flapping** | Rapid false-positive storm freezes UI or locks out user | Bounded queues, anti-loop guard (`8/15 s`), `Quick Shield` & `Ctrl+Alt+Shift+D` guaranteed recovery |
| **Privilege Escalation** | Running elevated exposes Python/Qt DLL hijack | Standard user manifest (`asInvoker`), read-only install dir, safe PyInstaller DLL loading |

---

## 3. Built-In Privacy Center Self-Audit Specification
When the user clicks **Run Privacy Self-Audit**, `telemetry/privacy_auditor.py` checks live:
1. **No Saved Media:** Scans `%LOCALAPPDATA%\AirSign\` recursively for image/video extensions → expects `0`.
2. **Zero Active Network Sockets:** Calls `psutil.Process().net_connections(kind="inet")` → expects `0`.
3. **Model Integrity:** Re-computes SHA-256 on all bundled `.tflite`/`.task` assets → expects `VERIFIED`.
4. **Biometric Re-ID Status:** Confirms `OFF` (no `reid.bin`) or `OPT-IN (DPAPI encrypted)`.
5. **Config Permissions / Integrity:** Confirms JSON parses cleanly with safe bounds (`allow_auto_os_lock` explicitly displayed).
6. **Camera Handle State:** Shows live hardware capture status (`ACTIVE` / `PAUSED` / `DISCONNECTED`).

---

## 4. Secure Coding Rules
- Forbidden: `eval`, `exec`, `pickle`, `yaml.load`, `shell=True`, `WH_KEYBOARD_LL`, `BitBlt`/`PrintWindow` screen scraping, unparameterized SQL, writing mutable state into install directory.
- Redact `Path.home()` → `<USER_HOME>` in all log files.
- Run `pip-audit` on pinned requirements before every release build.
