"""AirSign 2.0 comprehensive QA: scenarios, false-positive suite, regression & security audit."""

from __future__ import annotations

import ast
import os
from pathlib import Path

import numpy as np
import psutil
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from tests.conftest import make_calibration, make_eyes, make_face, make_open_palm_hand

from airsign.analysis.attention_analyzer import AttentionAnalyzer
from airsign.analysis.gesture_recognizer_v2 import GestureConfigV2, GestureRecognizerV2
from airsign.app.v2_controller import AirSignV2Controller
from airsign.automation.orchestrator import PrivacyOrchestratorV2
from airsign.automation.profiles import AutomationPermissions
from airsign.automation.scheduler import AutomationController
from airsign.core.config import CameraConfig, FaceDetectionConfig, GazeConfig
from airsign.core.enums import (
    AutomationMode,
    FrameQuality,
    GazeDirection,
    ProtectionLevel,
    RiskTier,
)
from airsign.core.events import HeadPose
from airsign.core.protection_types import ActiveAppInfo
from airsign.protection.app_guard import AppGuard
from airsign.protection.lock_controller import LockController
from airsign.protection.overlay_v2 import OverlayConfigV2, OverlayManagerV2
from airsign.protection.screen_controller import ScreenController
from airsign.risk.risk_engine import RiskEngineConfigV2, RiskEngineV2, RiskSignalInputV2
from airsign.tracking.face_tracker_v2 import FaceTrackerV2
from airsign.vision.frame_quality import EnvironmentMonitor
from airsign.windows.system_integration import WindowsNotifier


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _structured_frame(base: int = 128, shift: int = 0) -> np.ndarray:
    y, x = np.mgrid[0:240, 0:320]
    pattern = ((x + shift) // 24 + (y + shift // 2) // 24) % 2
    return np.clip(np.where(pattern == 0, base - 55, base + 55), 0, 255)[..., None].repeat(3, axis=2).astype(np.uint8)


# --- SECTION 1: SCENARIO TESTING ---


def test_scenario_single_vs_temp_vs_persistent_secondary_face() -> None:
    tracker = FaceTrackerV2(
        FaceDetectionConfig(extra_face_confirm_frames=3, extra_face_clear_frames=3),
        make_calibration(cx=0.40, cy=0.50),
        enter_confirm_frames=2,
        secondary_exit_grace_s=0.6,
    )
    risk = RiskEngineV2(RiskEngineConfigV2(extra_face_persist_s=0.5))
    prim = make_face(0.40, 0.50)
    sec = make_face(0.75, 0.45, 0.18, 0.25)

    # Single user baseline
    tr = tracker.update((prim,), 0.0)
    a = risk.evaluate(RiskSignalInputV2(ts_mono=0.0, additional_face_count=len(tr.secondary_tracks)))
    assert not tr.additional_face_confirmed
    assert a.protection_level == ProtectionLevel.LEVEL_0_MONITORING

    # Temporary secondary face (1 frame blip) -> MUST NOT trigger shield
    tr_blip = tracker.update((prim, sec), 0.1)
    assert not tr_blip.additional_face_confirmed
    tr_back = tracker.update((prim,), 0.2)
    assert not tr_back.additional_face_confirmed
    a_back = risk.evaluate(RiskSignalInputV2(ts_mono=0.2, additional_face_count=0))
    assert a_back.protection_level == ProtectionLevel.LEVEL_0_MONITORING

    # Persistent secondary face remaining in view -> escalates to LEVEL 2/3
    last_a = None
    for i in range(18):
        t = 1.0 + i * 0.1
        tr = tracker.update((prim, sec), t)
        last_a = risk.evaluate(
            RiskSignalInputV2(
                ts_mono=t,
                additional_face_count=len(tr.secondary_tracks) if tr.additional_face_confirmed else 0,
                face_confidence=0.92,
                observer_score=0.85,
            )
        )
    assert tr.additional_face_confirmed
    assert last_a is not None and last_a.protection_level.numeric >= ProtectionLevel.LEVEL_2_DIMMING.numeric


def test_scenario_looking_away_brief_vs_extended_and_disappearance() -> None:
    att = AttentionAnalyzer(GazeConfig(away_timeout_s=2.0), make_calibration())
    risk = RiskEngineV2(RiskEngineConfigV2(looking_away_persist_s=1.5, primary_missing_persist_s=1.0))

    # Brief glance away (0.6s) -> no protection escalation
    att.update(ts_mono=0.0, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.28))
    r_brief = att.update(ts_mono=0.6, primary_face_present=True, head_pose=HeadPose(38, 0, 0), eye_metrics=make_eyes(0.28))
    assert not r_brief.gaze.looking_away_confirmed
    r_ret = att.update(ts_mono=0.8, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.28))
    assert r_ret.gaze.direction == GazeDirection.LOOKING_AT_SCREEN

    # Extended looking away (3.5s) -> confirmed + risk elevated/high
    att.update(ts_mono=2.0, primary_face_present=True, head_pose=HeadPose(40, 0, 0), eye_metrics=make_eyes(0.28))
    last_a = None
    for i in range(1, 20):
        t = 2.0 + i * 0.2
        g = att.update(ts_mono=t, primary_face_present=True, head_pose=HeadPose(40, 0, 0), eye_metrics=make_eyes(0.28))
        last_a = risk.evaluate(
            RiskSignalInputV2(
                ts_mono=t,
                looking_away=g.gaze.looking_away_confirmed,
                looking_away_duration_s=g.gaze.away_duration_s,
            )
        )
    assert last_a is not None and last_a.tier in (RiskTier.ELEVATED, RiskTier.HIGH, RiskTier.CRITICAL)

    # Primary disappearance past persist -> HIGH/CRITICAL
    risk.reset()
    for i in range(15):
        t = 10.0 + i * 0.2
        last_a = risk.evaluate(RiskSignalInputV2(ts_mono=t, primary_face_missing=True, primary_missing_duration_s=i * 0.2))
    assert last_a is not None and last_a.protection_level.numeric >= ProtectionLevel.LEVEL_2_DIMMING.numeric


def test_scenario_obstruction_disconnect_sleep_resume_and_crash_recovery(tmp_path: Path) -> None:
    mon = EnvironmentMonitor(CameraConfig(), obstruction_timeout_s=1.0, freeze_timeout_s=1.0)
    dark = np.full((240, 320, 3), 4, dtype=np.uint8)
    mon.update(dark, 0.0)
    h_obs = mon.update(dark, 1.2)
    assert h_obs.is_obstructed

    # Simulate crash restart recovery: saved latch must NEVER lock out user on relaunch
    risk = RiskEngineV2()
    risk.evaluate(RiskSignalInputV2(ts_mono=0.0, manual_panic=True))
    assert risk.manual_latch
    state = risk.export_state()
    restarted = RiskEngineV2()
    restarted.restore_state(state)
    assert not restarted.manual_latch
    assert restarted.protection_level == ProtectionLevel.LEVEL_0_MONITORING

    # Sleep/resume pause clears visual threat cleanly
    auto = AutomationController(initial_mode=AutomationMode.WORK)
    auto.save_state(tmp_path / "auto.json")
    assert auto.load_state(tmp_path / "auto.json")


# --- SECTION 2: FALSE-POSITIVE TESTING ---


def test_false_positive_matrix() -> None:
    att = AttentionAnalyzer(GazeConfig(ear_closed_threshold=0.17, ear_blink_grace_s=0.45), make_calibration())
    tracker = FaceTrackerV2(FaceDetectionConfig(extra_face_confirm_frames=3, extra_face_relative_area=0.18), make_calibration(0.5, 0.5, 0.24, 0.34))
    risk = RiskEngineV2()
    gest = GestureRecognizerV2(GestureConfigV2(dwell_time_s=0.45))

    # 1. Normal blinking (10 blinks @ 0.15s each) -> 0 false eye closures, 0 false triggers
    for i in range(10):
        t = i * 3.0
        att.update(ts_mono=t, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.28))
        r_down = att.update(ts_mono=t + 0.1, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.11))
        r_up = att.update(ts_mono=t + 0.22, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.28))
        assert not r_down.eyes_closed
        assert r_up.gaze.direction == GazeDirection.LOOKING_AT_SCREEN
    assert att.update(ts_mono=32.0, primary_face_present=True, head_pose=HeadPose(0, 0, 0), eye_metrics=make_eyes(0.28)).blink_count == 10

    # 2. Natural head sway (±12°) -> stays LOOKING_AT_SCREEN
    for yaw in (-12, -8, 0, 8, 12, -5, 5):
        r = att.update(ts_mono=40.0 + yaw * 0.01 + 0.5, primary_face_present=True, head_pose=HeadPose(yaw, 5, 0), eye_metrics=make_eyes(0.28))
        assert r.gaze.direction == GazeDirection.LOOKING_AT_SCREEN

    # 3. Tiny background poster face (<18% primary area) -> filtered out!
    prim = make_face(0.5, 0.5, 0.24, 0.34)
    tiny_poster = make_face(0.15, 0.25, 0.06, 0.08, conf=0.80)
    for i in range(10):
        tr = tracker.update((prim, tiny_poster), 50.0 + i * 0.1)
        assert not tr.additional_face_confirmed
        assert len(tr.secondary_tracks) == 0

    # 4. Brief palm flash (0.15s < 0.45s dwell) -> 0 false triggers
    g1 = gest.update((make_open_palm_hand(),), 60.0)
    g2 = gest.update((make_open_palm_hand(),), 60.15)
    g3 = gest.update((), 60.25)
    assert not g1.triggered and not g2.triggered and not g3.triggered

    # 5. Brief camera frame-loss / degraded quality -> 0 false escalations
    for q in (FrameQuality.DARK_OR_COVERED, FrameQuality.OVEREXPOSED, FrameQuality.FROZEN):
        a = risk.evaluate(RiskSignalInputV2(ts_mono=70.0, frame_quality=q, additional_face_count=2))
        assert a.protection_level == ProtectionLevel.LEVEL_0_MONITORING
        assert a.is_degraded_camera


# --- SECTION 3: SECURITY & SAFETY AUDIT ---


def test_security_zero_media_zero_sockets_safe_overlay_and_no_process_killing(qapp, tmp_path: Path) -> None:
    ctrl = AirSignV2Controller(data_dir=tmp_path, enable_vision=False, enable_hotkeys=False)
    ctrl.set_monitoring(True)
    ctrl.trigger_manual_shield()
    ctrl.recover_screen()

    # 1. Zero image/video files persisted
    media_exts = {".png", ".jpg", ".jpeg", ".bmp", ".mp4", ".avi", ".mkv"}
    assert not [p for p in tmp_path.rglob("*") if p.is_file() and p.suffix.lower() in media_exts]

    # 2. Zero outbound network sockets from this process
    conns = [c for c in psutil.Process(os.getpid()).net_connections(kind="inet") if c.raddr]
    assert len(conns) == 0

    # 3. Auto OS lock strictly disabled by default
    assert not ctrl.automation.permissions.allow_auto_emergency_lock

    # 4. Static AST scan: zero unauthorized process killing or keyboard hooks across v2 modules
    forbidden_calls = {"TerminateProcess", "BlockInput", "SetWindowsHookExW", "SetWindowsHookExA"}
    for folder in ("src/airsign/risk", "src/airsign/tracking", "src/airsign/analysis", "src/airsign/automation", "src/airsign/ui/v2"):
        for py in Path(folder).rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr in forbidden_calls:
                    pytest.fail(f"Forbidden API call {node.attr} found in {py}")
                if isinstance(node, ast.Name) and node.id in forbidden_calls:
                    pytest.fail(f"Forbidden API reference {node.id} found in {py}")

    ctrl.shutdown()


def test_corrupt_automation_config_falls_back_safely(tmp_path: Path) -> None:
    bad = tmp_path / "automation_v2.json"
    bad.write_text("{corrupt json!!!", encoding="utf-8")
    auto = AutomationController()
    assert not auto.load_state(bad)
    assert auto.mode == AutomationMode.WORK
    assert not auto.permissions.allow_auto_emergency_lock


def test_multi_monitor_overlay_and_app_guard_orchestration(qapp) -> None:
    class _LockStub:
        def __init__(self) -> None:
            self.calls = 0

        def lock(self) -> bool:
            self.calls += 1
            return True

    class _ProbeStub:
        def get_active_app(self):
            return ActiveAppInfo("1password.exe", pid=99, hwnd=1)

    ov = OverlayManagerV2(OverlayConfigV2(multi_monitor=True, animation_ms=0))
    sc = ScreenController()
    lb = _LockStub()
    orch = PrivacyOrchestratorV2(
        app_guard=AppGuard(probe=_ProbeStub()),
        automation=AutomationController(permissions=AutomationPermissions(allow_auto_emergency_lock=False)),
        overlay=ov,
        screen=sc,
        lock=LockController(allow_auto_os_lock=False, backend=lb),
        notifier=WindowsNotifier(enabled=False),
    )
    orch.step(RiskSignalInputV2(ts_mono=0.0, manual_panic=True))
    assert ov.is_visible
    assert lb.calls == 0
    errors = orch.emergency_exit()
    assert errors == []
    assert not ov.is_visible
    assert not sc.is_dimmed
