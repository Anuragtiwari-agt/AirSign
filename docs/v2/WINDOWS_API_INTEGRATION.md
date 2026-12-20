# AirSign 2.0 — Windows API Integration & Limitations

**Document ID:** AS2-WIN-001  
**Version:** 2.0.0-draft  
**Principle:** Documented, least-privilege user-mode Win32 / PyWin32 / ctypes APIs **only**. Zero kernel drivers, zero DLL injection, zero global keyloggers.

---

## 1. API Integration Matrix

| Capability | Windows API / Library | Privilege Needed | Fallback / Failure Handling |
| --- | --- | --- | --- |
| **Global Hotkeys** | `user32.RegisterHotKey` (`MOD_NOREPEAT`) / `UnregisterHotKey` | Standard user | Reports `CONFLICT` badge in Gesture Studio; app runs normally |
| **Workstation Lock** | `user32.LockWorkStation()` | Standard user | Logs error; keeps fullscreen Privacy Overlay active |
| **Session Lock/Unlock** | `wtsapi32.WTSRegisterSessionNotification` → `WM_WTSSESSION_CHANGE` (`WTS_SESSION_LOCK`/`UNLOCK`) | Standard user | App continues safely; user can pause manually |
| **Power Suspend/Resume** | `WM_POWERBROADCAST` (`PBT_APMSUSPEND`, `PBT_APMRESUMEAUTOMATIC`) | Standard user | Releases camera pre-sleep; 1.5 s settle delay on wake |
| **Idle Detection** | `user32.GetLastInputInfo()` + `kernel32.GetTickCount64()` | Standard user | Disable idle rule safely if query fails |
| **Foreground App Query** | `GetForegroundWindow()` → `GetWindowThreadProcessId()` → `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` → `QueryFullProcessImageNameW` | Standard user | Returns `None` / `UNKNOWN_PROCESS` on elevated/SYSTEM windows |
| **External Display Detection** | `QGuiApplication.screens()`, `screenAdded`, `screenRemoved`, `geometryChanged` (+ `WM_DISPLAYCHANGE`) | Standard user | Re-syncs overlays & clamps Quick Shield coordinates |
| **Overlay Z-Order & Affinity** | `SetWindowPos(HWND_TOPMOST, SWP_NOACTIVATE)` + optional `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` (Win10 2004+/11) | Standard user | AirSign's **own** windows only; graceful no-op if unsupported |
| **Fluent Dark Frame** | `dwmapi.DwmSetWindowAttribute` (`DWMWA_USE_IMMERSIVE_DARK_MODE=20`, `DWMWA_WINDOW_CORNER_PREFERENCE=33`, optional `DWMWA_SYSTEMBACKDROP_TYPE=38` on Win11 ≥22621) | Standard user | Styled opaque dark navy fallback on Win10 |
| **Optional Re-ID Secret Storage** | `win32crypt.CryptProtectData` / `CryptUnprotectData` (Windows DPAPI, current user scope) | Standard user | Re-ID disabled if DPAPI unavailable |
| **Single-Instance Guard** | `kernel32.CreateMutexW(None, False, r"Local\AirSign_SingleInstance_Mutex_v1")` | Standard user | Logs & exits `0` cleanly (preventing camera lock clash) |
| **Launch at Sign-In** | `winreg` `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` | Standard user | Explicit opt-in checkbox only; removed cleanly on uninstall |
| **Webcam Discovery** | Windows PnP `Camera,Image` FriendlyName + `cv2.CAP_DSHOW` / `CAP_MSMF` fallback | Standard user | Falls back to generic `Camera N` labels |

---

## 2. Explicit Windows Platform Limitations (NO Invented Capabilities)

1. **No Universal Third-Party App Pause/Blur API:** Windows does not let a standard desktop app selectively blur, redact, or pause arbitrary apps (Chrome tabs, Electron apps, PDF viewers, UWP apps). `App Guard` applies policies safely using AirSign's global overlay/dimmer/profile switcher.
2. **Secure Desktop Isolation (`winlogon` / UAC):** User-mode apps cannot draw over UAC consent prompts, the Windows Lock Screen, or `Ctrl+Alt+Del`.
3. **Exclusive-Fullscreen Surfaces:** DirectX/Vulkan exclusive-fullscreen games and hardware DRM video overlays may render above topmost Qt overlays. Borderless windowed apps are covered normally.
4. **Input Blocking Not Used:** AirSign never calls `BlockInput()` (requires Admin and risks locking users out) and never installs `WH_KEYBOARD_LL` / `WH_MOUSE_LL`.
5. **Hardware Brightness (DDC/CI) Not Assumed:** Many laptop panels and external monitors ignore DDC/CI or require vendor drivers. `ScreenController` uses a dedicated translucent overlay instead.
6. **Camera Exclusivity:** UVC webcams allow only one exclusive client on many drivers unless Windows Camera Frame Server shares them; Zoom/Teams opening the camera may trigger `RECONNECTING` / `DEGRADED_SECURITY` until released (handled automatically by `Meeting Mode`).
7. **Windows SmartScreen:** Unsigned binaries trigger "Unknown Publisher" warnings on other PCs; EV/OV Authenticode signing is planned in `RELEASE_PLAN.md`.
