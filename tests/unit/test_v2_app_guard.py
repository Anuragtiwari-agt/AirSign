"""Unit tests for AirSign 2.0 AppGuard (profiles, CRUD, sensitivity, event tracking)."""

from __future__ import annotations

import pytest

from airsign.core.enums import AppPolicyDecision, ProtectionLevel
from airsign.core.errors import ConfigValidationError
from airsign.core.protection_types import ActiveAppInfo
from airsign.protection.app_guard import AppGuard, AppProfile


class _FakeProbe:
    def __init__(self, app: ActiveAppInfo | None = None) -> None:
        self.app = app

    def get_active_app(self) -> ActiveAppInfo | None:
        return self.app


def test_app_guard_profile_crud_and_validation() -> None:
    guard = AppGuard(probe=_FakeProbe())
    assert guard.get_profile("keepassxc.exe") is not None
    assert guard.get_profile("zoom.exe") is not None

    guard.upsert_profile(AppProfile("MyBankApp.EXE", mode="strict", sensitivity_multiplier=1.6, min_level_override=ProtectionLevel.LEVEL_2_DIMMING))
    p = guard.get_profile("mybankapp.exe")
    assert p is not None
    assert p.sensitivity_multiplier == 1.6
    assert p.min_level_override == ProtectionLevel.LEVEL_2_DIMMING

    assert guard.remove_profile("mybankapp.exe")
    assert guard.get_profile("mybankapp.exe") is None

    with pytest.raises(ConfigValidationError):
        AppProfile("bad.exe", mode="kill_process").normalized()
    with pytest.raises(ConfigValidationError):
        AppProfile("bad.exe", sensitivity_multiplier=5.0).normalized()


def test_app_guard_evaluation_and_metadata_only_events() -> None:
    probe = _FakeProbe(ActiveAppInfo("keepassxc.exe", pid=4242, hwnd=101, window_title="SECRET VAULT"))
    guard = AppGuard(probe=probe)

    ev_strict = guard.evaluate()
    assert ev_strict.decision == AppPolicyDecision.PROTECTED_STRICT
    assert ev_strict.sensitivity_multiplier > 1.0
    assert not ev_strict.app_excluded

    logged = guard.record_event(ts_mono=1.0, evaluation=ev_strict, protection_level=ProtectionLevel.LEVEL_2_DIMMING, risk_score=58.0)
    assert logged is not None
    assert logged.process_name == "keepassxc.exe"
    assert not hasattr(logged, "window_title")

    # Duplicate state does not spam history
    assert guard.record_event(ts_mono=1.1, evaluation=ev_strict, protection_level=ProtectionLevel.LEVEL_2_DIMMING, risk_score=58.0) is None

    # Excluded meeting app relaxes monitoring
    probe.app = ActiveAppInfo("zoom.exe", pid=777, hwnd=202)
    ev_zoom = guard.evaluate()
    assert ev_zoom.app_excluded
    assert ev_zoom.decision == AppPolicyDecision.EXCLUDED
    assert ev_zoom.sensitivity_multiplier == 0.0
