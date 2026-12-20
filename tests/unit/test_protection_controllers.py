"""Unit tests for LockController, WindowController, ActionManager, and hotkey parsing."""

from __future__ import annotations

import pytest

from airsign.core.enums import (
    AppPolicyDecision,
    AppPolicyMode,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)
from airsign.core.protection_types import (
    ActiveAppInfo,
    ProtectionDecision,
    WindowPolicyConfig,
)
from airsign.protection.action_manager import ActionManager
from airsign.protection.lock_controller import LockController
from airsign.protection.window_controller import WindowController
from airsign.windows.hotkeys import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    MOD_SHIFT,
    parse_hotkey_combo,
)


class _FakeLockBackend:
    def __init__(self, result: bool = True) -> None:
        self.result = result
        self.calls = 0

    def lock(self) -> bool:
        self.calls += 1
        return self.result


class _FakeProbe:
    def __init__(self, app: ActiveAppInfo | None) -> None:
        self.app = app

    def get_active_app(self) -> ActiveAppInfo | None:
        return self.app


class _FakeOverlay:
    def __init__(self) -> None:
        self.shown = False
        self.disposed = False
        self.last_reason: ThreatReason | None = None

    def show(self, *, reason: ThreatReason = ThreatReason.NONE, message: str = "", manual_latch: bool = False) -> None:
        self.shown = True
        self.last_reason = reason

    def hide(self) -> None:
        self.shown = False

    def dispose(self) -> None:
        self.disposed = True
        self.shown = False


class _FakeDim:
    def __init__(self) -> None:
        self.opacity = 0.0
        self.disposed = False

    def set_dim(self, opacity: float, *, click_through: bool = True) -> None:
        self.opacity = opacity

    def clear(self) -> None:
        self.opacity = 0.0

    def dispose(self) -> None:
        self.disposed = True
        self.opacity = 0.0


def test_lock_controller_safety_gate_and_cooldown() -> None:
    backend = _FakeLockBackend(result=True)
    lc = LockController(allow_auto_os_lock=False, cooldown_s=5.0, backend=backend)

    ok_auto, reason = lc.lock_workstation(manual=False, now_mono=0.0)
    assert ok_auto is False and reason == "auto_lock_disabled"
    assert backend.calls == 0

    ok_man, reason_man = lc.lock_workstation(manual=True, now_mono=1.0)
    assert ok_man is True and reason_man == "locked"
    assert backend.calls == 1

    # Cooldown prevents rapid repeat
    ok_cd, reason_cd = lc.lock_workstation(manual=True, now_mono=2.0)
    assert ok_cd is False and reason_cd == "cooldown_active"
    assert backend.calls == 1

    # Opt-in auto lock works after cooldown
    lc.set_allow_auto_os_lock(True)
    ok_opt, _ = lc.lock_workstation(manual=False, now_mono=10.0)
    assert ok_opt is True
    assert backend.calls == 2


def test_window_controller_policy_modes_and_adapter_fallback() -> None:
    cfg = WindowPolicyConfig(
        mode=AppPolicyMode.ONLY_PROTECTED_APPS,
        protected_apps=("keepassxc.exe",),
        excluded_apps=("zoom.exe",),
    )
    wc = WindowController(cfg, probe=_FakeProbe(ActiveAppInfo("keepassxc.exe", 1, 1)))
    dec, _ = wc.evaluate_policy()
    assert dec == AppPolicyDecision.PROTECTED_STRICT

    dec_excl, _ = wc.evaluate_policy(ActiveAppInfo("Zoom.exe", 2, 2))
    assert dec_excl == AppPolicyDecision.EXCLUDED

    dec_out, _ = wc.evaluate_policy(ActiveAppInfo("notepad.exe", 3, 3))
    assert dec_out == AppPolicyDecision.OUT_OF_SCOPE

    handled = wc.notify_protection_started(ThreatReason.EXTRA_FACE)
    assert handled == ["GlobalOverlayAppAdapter"]


def test_action_manager_lock_failure_falls_back_to_overlay_and_safe_shutdown() -> None:
    ov = _FakeOverlay()
    dm = _FakeDim()
    lc = LockController(allow_auto_os_lock=False, backend=_FakeLockBackend(result=False))
    wc = WindowController(probe=_FakeProbe(ActiveAppInfo("code.exe", 1, 1)))
    am = ActionManager(overlay=ov, screen=dm, lock=lc, windows=wc)

    dec_lock = ProtectionDecision(
        ts_mono=1.0,
        state=ProtectionState.PROTECTION_ACTIVE,
        prev_state=ProtectionState.MONITORING,
        transitioned=True,
        risk_score=100.0,
        raw_risk_score=100.0,
        action=ProtectionAction.LOCK_OS,
        reason=ThreatReason.MANUAL_HOTKEY,
        manual_latch=True,
        warning_message="Manual lock",
    )
    am.apply(dec_lock)
    # Lock backend failed -> safe fallback keeps overlay active!
    assert ov.shown is True

    am.safe_shutdown()
    assert ov.shown is False and ov.disposed is True
    assert dm.opacity == 0.0 and dm.disposed is True


def test_parse_hotkey_combo_valid_and_invalid() -> None:
    mods, vk = parse_hotkey_combo("Ctrl+Alt+Shift+P")
    assert mods == (MOD_NOREPEAT | MOD_CONTROL | MOD_ALT | MOD_SHIFT)
    assert vk == ord("P")

    with pytest.raises(ValueError):
        parse_hotkey_combo("Ctrl+Alt")
    with pytest.raises(ValueError):
        parse_hotkey_combo("Ctrl+InvalidKey")
