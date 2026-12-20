# AirSign 2.0 — State Machine Design

**Document ID:** AS2-FSM-001  
**Version:** 2.0.0-draft

---

## 1. Canonical 9-State Privacy FSM

AirSign 2.0 extends `v1.0.0`'s 7 states with two essential operational states:
- **`DEGRADED_SECURITY`:** Camera obstructed, low-light blinding, or partial model failure — monitoring continues at reduced confidence with visible amber warning, while manual shields/hotkeys remain 100% active.
- **`LOCKED`:** Windows OS session locked (`WTS_SESSION_LOCK`); webcam LED turned off cleanly until unlock.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> MONITORING : Arm / Auto-Arm
    IDLE --> PAUSED : Start Paused
    IDLE --> PROTECTION_ACTIVE : Manual Panic / Lock
    IDLE --> ERROR : Fatal Init Error

    MONITORING --> IDLE : Disarm / Quit
    MONITORING --> PAUSED : User Pause / Meeting Mode / Schedule
    MONITORING --> DEGRADED_SECURITY : Obstruction / Dark / Model Partial Fail
    MONITORING --> ERROR : Camera Disconnected
    MONITORING --> SUSPICIOUS : risk >= suspicious_thr (debounced)
    MONITORING --> PROTECTION_ACTIVE : risk >= protect_thr OR Instant Trigger

    DEGRADED_SECURITY --> MONITORING : Quality / Model Restored
    DEGRADED_SECURITY --> ERROR : Camera Disconnected
    DEGRADED_SECURITY --> PROTECTION_ACTIVE : Manual Panic / Working Signal Alert
    DEGRADED_SECURITY --> PAUSED : User Pause

    SUSPICIOUS --> MONITORING : risk < recover_thr & no active signals
    SUSPICIOUS --> PROTECTION_ACTIVE : risk >= protect_thr OR Instant Trigger
    SUSPICIOUS --> DEGRADED_SECURITY : Obstruction / Degraded Quality
    SUSPICIOUS --> PAUSED : User Pause / Excluded App
    SUSPICIOUS --> ERROR : Camera Lost

    PROTECTION_ACTIVE --> RECOVERY_PENDING : Auto-recover on & min_hold elapsed & safe
    PROTECTION_ACTIVE --> MONITORING : Manual Recovery Hotkey / Button / ThumbsUp*
    PROTECTION_ACTIVE --> LOCKED : Manual Lock OR Opt-In Auto-Lock (WTS confirmed)
    PROTECTION_ACTIVE --> IDLE : Clean Shutdown
    PROTECTION_ACTIVE --> PAUSED : User Pause (unlatched)

    RECOVERY_PENDING --> MONITORING : recovery_countdown reaches 0s
    RECOVERY_PENDING --> PROTECTION_ACTIVE : Threat returns (cancels countdown!)
    RECOVERY_PENDING --> SUSPICIOUS : Partial elevated risk returns
    RECOVERY_PENDING --> MONITORING : Manual Recovery

    LOCKED --> MONITORING : WTS_SESSION_UNLOCK (auto_resume=True)
    LOCKED --> PAUSED : WTS_SESSION_UNLOCK (auto_resume=False)

    PAUSED --> MONITORING : Resume / Schedule Start
    PAUSED --> PROTECTION_ACTIVE : Manual Panic / Lock
    PAUSED --> IDLE : Quit

    ERROR --> MONITORING : Camera Reconnected
    ERROR --> DEGRADED_SECURITY : Partial Recovery
    ERROR --> PROTECTION_ACTIVE : Manual Panic / Lock
    ERROR --> PAUSED : User Pause
    ERROR --> IDLE : Quit
```

*(\* `Thumbs Up` recovery gesture only works when `manual_latch == False` AND `additional_face_count == 0`!)*

---

## 2. State Behavior Matrix

| State | Camera Active | Inference Active | Visual Shield | Tray Dot | Recovery Path |
| --- | --- | --- | --- | --- | --- |
| `IDLE` | No | No | None | Slate `#93A4BA` | Arm / Toggle ON |
| `MONITORING` | Yes | Full profile rate | None | Emerald `#36D99A` | — |
| `DEGRADED_SECURITY` | Yes | Reduced / available models | Optional toast + amber pill | Amber `#F3BD59` | Lighting/camera/model restored |
| `SUSPICIOUS` | Yes | Boosted face/gaze rate | Soft dim (`click_through=True`) or notify | Amber `#F3BD59` | Risk decays below `recover_thr` |
| `PROTECTION_ACTIVE` | Yes (to detect clear) | Lightweight face check (`4 Hz`) | Fullscreen overlay / heavy dim | Coral Red `#FF5D6C` (or Cyan `#55C8FF` if manual) | Auto countdown (if unlatched) OR Recover hotkey/btn |
| `RECOVERY_PENDING` | Yes | Lightweight check | Overlay showing **Countdown ring** (`e.g. 1.5s`) | Amber-Green | Countdown hits `0s` → `MONITORING` |
| `LOCKED` | **No (LED off)** | No | Windows OS Lock Screen | Slate Cyan | `WTS_SESSION_UNLOCK` |
| `PAUSED` | No (LED off) | No | None | Slate `#93A4BA` | Resume / Schedule / Hotkey |
| `ERROR` | Retrying (backoff) | No | None (unless manual latched!) | Coral Outline | Camera reconnect |

---

## 3. Precedence & Safety Invariants
1. **Shutdown (`IDLE`)** overrides everything (clears all visuals cleanly).
2. **Manual Emergency Lock** (`Ctrl+Alt+Shift+L` or Fist if mapped) always works in *every* state, regardless of `allow_auto_os_lock`.
3. **Manual Panic Latch** (`Ctrl+Alt+Shift+P` or Quick Shield Protect button) sets `manual_latch = True`: **never auto-recovers**, even across camera disconnect or `Thumbs Up`.
4. **Anti-Loop Flapping Guard:** If `≥ loop_guard_max_triggers` (`8`) activations occur within `loop_guard_window_s` (`15 s`), automatic visual triggers pause for `loop_guard_cooldown_s` (`5 s`) while manual controls stay active.
5. **Excluded App / Meeting Mode:** Suspends *automatic* visual threats only — manual panic and emergency lock still fire immediately.
6. **Recovery Countdown Integrity:** Any returning threat during `RECOVERY_PENDING` immediately aborts the countdown and snaps back to `PROTECTION_ACTIVE` with zero flicker.
