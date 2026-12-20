"""Immutable DTOs and validated configuration for Phase 3 Privacy Protection Engine."""

from __future__ import annotations

from dataclasses import dataclass, field

from airsign.core.enums import (
    AppPolicyDecision,
    AppPolicyMode,
    OverlayStyle,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)


@dataclass(frozen=True, slots=True)
class PrivacySignalInput:
    """Normalized snapshot of detection & user control signals fed to PrivacyEngine."""

    ts_mono: float
    extra_face_detected: bool = False
    primary_face_missing: bool = False
    looking_away: bool = False
    looking_at_screen: bool = False
    palm_gesture_triggered: bool = False
    manual_hotkey_triggered: bool = False
    manual_button_triggered: bool = False
    manual_lock_requested: bool = False
    recovery_requested: bool = False
    camera_connected: bool = True
    error_message: str | None = None
    active_app_process: str | None = None
    app_policy_decision: AppPolicyDecision = AppPolicyDecision.NORMAL


@dataclass(frozen=True, slots=True)
class PrivacyEngineConfig:
    """Configurable thresholds, persistence, debouncing, safety, and recovery settings."""

    # Threat scoring weights (normalized against thresholds [0..100])
    weight_extra_face: float = 85.0
    weight_primary_missing: float = 70.0
    weight_looking_away: float = 55.0
    weight_palm_gesture: float = 100.0
    strict_app_multiplier: float = 1.25

    # Risk score thresholds
    suspicious_threshold: float = 35.0
    protect_threshold: float = 65.0
    recovery_score_threshold: float = 20.0

    # Score smoothing (seconds)
    attack_tau_s: float = 0.25
    release_tau_s: float = 1.00

    # Persistence / debouncing (seconds)
    extra_face_persist_s: float = 0.25
    primary_missing_persist_s: float = 1.20
    looking_away_persist_s: float = 1.50
    suspicious_debounce_s: float = 0.30

    # Protection hold & recovery
    min_protection_hold_s: float = 1.50
    recovery_hold_s: float = 1.50
    auto_recover_enabled: bool = True
    # Safety cap: automatic un-latched overlay clears cleanly if left stuck > 0 (0 disables)
    max_auto_overlay_s: float = 0.0

    # Anti-infinite-loop guard: max rapid activations inside window before cooldown pause
    loop_guard_max_triggers: int = 8
    loop_guard_window_s: float = 15.0
    loop_guard_cooldown_s: float = 5.0

    # Action mapping per threat reason
    action_suspicious: ProtectionAction = ProtectionAction.DIM
    action_extra_face: ProtectionAction = ProtectionAction.OVERLAY
    action_primary_missing: ProtectionAction = ProtectionAction.OVERLAY
    action_looking_away: ProtectionAction = ProtectionAction.DIM
    action_palm_gesture: ProtectionAction = ProtectionAction.OVERLAY
    action_manual_protect: ProtectionAction = ProtectionAction.OVERLAY

    # SAFETY: Automatic Windows OS locking MUST be explicitly opted in!
    allow_auto_os_lock: bool = False
    auto_lock_after_s: float = 30.0
    lock_cooldown_s: float = 10.0

    # Camera disconnect behavior
    camera_error_triggers_error_state: bool = True
    keep_manual_protection_on_camera_loss: bool = True


@dataclass(frozen=True, slots=True)
class OverlayConfig:
    style: OverlayStyle = OverlayStyle.FROSTED_NAVY
    show_reason: bool = True
    custom_message: str = "Privacy Shield Active"
    allow_click_to_recover_when_safe: bool = True
    allow_escape_recovery_when_unlatched: bool = True
    recovery_hint: str = "Press Ctrl+Alt+Shift+D or click Recover to resume"
    exclude_from_capture: bool = False
    reassert_topmost_ms: int = 1000


@dataclass(frozen=True, slots=True)
class DimConfig:
    suspicious_opacity: float = 0.48
    active_opacity: float = 0.78
    min_opacity: float = 0.15
    max_opacity: float = 0.95
    click_through_on_suspicious: bool = True
    fade_duration_ms: int = 180


@dataclass(frozen=True, slots=True)
class WindowPolicyConfig:
    mode: AppPolicyMode = AppPolicyMode.ALWAYS
    protected_apps: tuple[str, ...] = (
        "keepassxc.exe",
        "1password.exe",
        "bitwarden.exe",
        "windowsterminal.exe",
        "powershell.exe",
    )
    excluded_apps: tuple[str, ...] = (
        "zoom.exe",
        "teams.exe",
        "ms-teams.exe",
    )


@dataclass(frozen=True, slots=True)
class HotkeyConfig:
    panic_protect: str = "Ctrl+Alt+Shift+P"
    recover_dismiss: str = "Ctrl+Alt+Shift+D"
    manual_lock: str = "Ctrl+Alt+Shift+L"
    toggle_pause: str = "Ctrl+Alt+Shift+S"


@dataclass(frozen=True, slots=True)
class ActiveAppInfo:
    process_name: str
    pid: int
    hwnd: int
    window_title: str = ""  # Optional runtime inspection only; never logged to disk by default


@dataclass(frozen=True, slots=True)
class ProtectionTransition:
    ts_mono: float
    prev_state: ProtectionState
    new_state: ProtectionState
    reason: ThreatReason
    risk_score: float
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ProtectionDecision:
    """Output command snapshot emitted on every PrivacyEngine evaluation."""

    ts_mono: float
    state: ProtectionState
    prev_state: ProtectionState
    transitioned: bool
    risk_score: float
    raw_risk_score: float
    action: ProtectionAction
    reason: ThreatReason
    manual_latch: bool
    warning_message: str = ""
    dim_opacity: float = 0.0
    click_through: bool = True
    error_message: str | None = None
    loop_guard_active: bool = False
    active_reasons: tuple[ThreatReason, ...] = field(default_factory=tuple)
