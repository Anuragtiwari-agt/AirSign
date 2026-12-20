"""Integration tests for AirSign 2.0 OverlayV2, QuickShield, AppGuard, Lock, Hotkeys & Orchestrator."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.automation.orchestrator import PrivacyOrchestratorV2
from airsign.automation.scheduler import AutomationController
from airsign.core.enums import AutomationMode, FrameQuality, ProtectionLevel, RiskTier
from airsign.core.protection_types import ActiveAppInfo
from airsign.protection.app_guard import AppGuard
from airsign.protection.lock_controller import LockController
from airsign.protection.overlay_v2 import (
    SECURE_DESKTOP_LIMITATIONS,
    OverlayConfigV2,
    OverlayManagerV2,
)
from airsign.protection.quick_shield import QuickShieldWidget
from airsign.protection.screen_controller import ScreenController
from airsign.risk.risk_engine import RiskSignalInputV2
from airsign.windows.hotkeys import parse_hotkey_combo
from airsign.windows.system_integration import (
    ShutdownCoordinator,
    WindowsNotifier,
    enumerate_displays,
)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class _FakeLockBackend:
    def __init__(self) -> None:
        self.calls = 0

    def lock(self) -> bool:
        self.calls += 1
        return True


class _FakeProbe:
    def __init__(self, app: ActiveAppInfo | None = None) -> None:
        self.app = app

    def get_active_app(self) -> ActiveAppInfo | None:
        return self.app


def test_overlay_v2_animation_countdown_dismiss_and_limitations(qapp) -> None:
    recovered = []
    mgr = OverlayManagerV2(
        OverlayConfigV2(opacity=0.92, custom_message="Custom Shield Msg", animation_ms=0),
        on_recover=lambda: recovered.append(True),
    )
    mgr.show(
        message="Additional person detected",
        badge="LEVEL 3 • PRIVACY SHIELD",
        tier=RiskTier.CRITICAL,
        recovery_countdown_s=1.4,
        recovery_total_s=2.0,
    )
    assert mgr.is_visible
    assert mgr.window_count >= 1
    assert any("uac" in s.lower() for s in SECURE_DESKTOP_LIMITATIONS)

    mgr.emergency_dismiss()
    assert not mgr.is_visible
    mgr.dispose()


def test_quick_shield_and_display_enumeration_and_hotkey_parsing(qapp) -> None:
    displays = enumerate_displays()
    assert len(displays) >= 1

    qs = QuickShieldWidget()
    qs.update_status(score=62.0, tier=RiskTier.HIGH, monitoring_active=True)
    qs.clamp_to_screen()
    qs.close()

    mods, vk = parse_hotkey_combo("Ctrl+Alt+Shift+P")
    assert mods != 0 and vk == ord("P")


def test_shutdown_coordinator_lifo_and_fault_isolation() -> None:
    order: list[str] = []
    sc = ShutdownCoordinator()
    sc.register("first", lambda: order.append("first"))
    sc.register("boom", lambda: (_ for _ in ()).throw(RuntimeError("expected")))
    sc.register("last", lambda: order.append("last"))

    errors = sc.run_all()
    assert order == ["last", "first"]
    assert len(errors) == 1
    assert sc.completed


def test_orchestrator_end_to_end_warning_dim_shield_lock_camera_error_and_exit(qapp) -> None:
    notifications: list[tuple[str, str, str]] = []
    lock_backend = _FakeLockBackend()
    probe = _FakeProbe(ActiveAppInfo("keepassxc.exe", pid=111, hwnd=1))

    overlay = OverlayManagerV2(OverlayConfigV2(animation_ms=0))
    screen = ScreenController()
    lock = LockController(allow_auto_os_lock=False, cooldown_s=1.0, backend=lock_backend)
    notifier = WindowsNotifier(sink=lambda t, m, s: notifications.append((t, m, s)), min_interval_s=0.0)
    auto = AutomationController(initial_mode=AutomationMode.WORK)
    guard = AppGuard(probe=probe)

    orch = PrivacyOrchestratorV2(
        app_guard=guard,
        automation=auto,
        overlay=overlay,
        screen=screen,
        lock=lock,
        notifier=notifier,
    )

    # 1. Clean baseline -> LEVEL 0
    a0 = orch.step(RiskSignalInputV2(ts_mono=0.0))
    assert a0.protection_level == ProtectionLevel.LEVEL_0_MONITORING
    assert not overlay.is_visible
    assert not screen.is_dimmed

    # 2. Additional face with strict app multiplier -> escalates to overlay
    orch.step(RiskSignalInputV2(ts_mono=0.5, additional_face_count=2, face_confidence=1.0, observer_score=0.9))
    a_sh = orch.step(RiskSignalInputV2(ts_mono=1.5, additional_face_count=2, face_confidence=1.0, observer_score=0.9))
    assert a_sh.protection_level.numeric >= ProtectionLevel.LEVEL_3_PRIVACY_SHIELD.numeric
    assert overlay.is_visible
    assert lock_backend.calls == 0  # auto lock blocked by default!

    # 3. Camera disconnect -> degraded warning notified without calling OS lock
    a_cam = orch.step(RiskSignalInputV2(ts_mono=2.0, camera_connected=False, frame_quality=FrameQuality.FROZEN))
    assert a_cam.is_degraded_camera
    assert any(sev == "error" for _, _, sev in notifications)
    assert lock_backend.calls == 0

    # 4. Explicit manual lock ALWAYS succeeds
    a_lock = orch.step(RiskSignalInputV2(ts_mono=5.0, manual_lock=True))
    assert a_lock.protection_level == ProtectionLevel.LEVEL_4_EMERGENCY
    assert lock_backend.calls == 1
    assert not overlay.is_visible

    # 5. Emergency exit cleans everything safely
    errors = orch.emergency_exit()
    assert errors == []
    assert not overlay.is_visible
    assert not screen.is_dimmed
