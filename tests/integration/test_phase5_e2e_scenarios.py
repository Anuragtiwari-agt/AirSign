"""Phase 5 Integration & Scenario-Based Test Suite (Scenarios 1–18).

Verifies full pipeline integration across FaceTracker, GazeAnalyzer,
GestureAnalyzer, PrivacyEngine, ActionManager, OverlayManager, ScreenController,
AirSignController, MainWindow, and SystemTrayController.
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from airsign.app.controller import AirSignController
from airsign.core.config import CameraConfig, FaceDetectionConfig, GazeConfig, GestureConfig
from airsign.core.enums import (
    CameraState,
    FrameQuality,
    GazeDirection,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)
from airsign.core.events import HeadPose
from airsign.core.protection_types import PrivacyEngineConfig, PrivacySignalInput
from airsign.privacy.face_tracker import FaceTracker
from airsign.privacy.gaze_analyzer import GazeAnalyzer
from airsign.privacy.gesture_analyzer import GestureAnalyzer
from airsign.privacy.privacy_engine import PrivacyEngine
from airsign.protection.action_manager import ActionManager
from airsign.protection.lock_controller import LockController
from airsign.protection.overlay_manager import OverlayManager
from airsign.protection.screen_controller import ScreenController
from airsign.protection.window_controller import WindowController
from airsign.ui.main_window import MainWindow
from airsign.vision.capture_worker import CaptureWorker
from airsign.vision.frame_quality import analyze_frame_quality
from airsign.vision.frame_slot import LatestFrameSlot
from conftest import FakeCameraSource, make_calibration, make_eyes, make_face, make_open_palm_hand


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def _make_stack():
    cal = make_calibration()
    ft = FaceTracker(FaceDetectionConfig(extra_face_confirm_frames=2, absence_grace_s=1.0), cal)
    gz = GazeAnalyzer(GazeConfig(away_timeout_s=1.5, ema_alpha_slow=1.0, ema_alpha_fast=1.0, use_iris_refinement=False), cal)
    gs = GestureAnalyzer(GestureConfig(dwell_time_s=0.35, cooldown_s=2.0))
    pe = PrivacyEngine(
        PrivacyEngineConfig(
            extra_face_persist_s=0.2,
            primary_missing_persist_s=0.2,
            looking_away_persist_s=0.2,
            suspicious_debounce_s=0.1,
            min_protection_hold_s=0.8,
            recovery_hold_s=0.8,
            attack_tau_s=0.0,
            release_tau_s=0.0,
        )
    )
    pe.start(0.0)
    return ft, gz, gs, pe


def _step(ft, gz, gs, pe, ts, *, faces=(), pose=None, hands=(), quality=FrameQuality.OK, cam_ok=True, recover=False, manual=False):
    fs = ft.update(faces, ts)
    g = gz.update(ts_mono=ts, primary_face_present=fs.primary_present, head_pose=pose, eye_metrics=make_eyes() if pose else None, frame_quality=quality)
    h = gs.update(hands, ts)
    dec = pe.process(
        PrivacySignalInput(
            ts_mono=ts,
            extra_face_detected=fs.extra_face_confirmed,
            primary_face_missing=fs.absence_confirmed,
            looking_away=g.looking_away_confirmed,
            looking_at_screen=(g.direction == GazeDirection.LOOKING_AT_SCREEN),
            palm_gesture_triggered=h.instant_privacy_trigger,
            manual_hotkey_triggered=manual,
            recovery_requested=recover,
            camera_connected=cam_ok,
        )
    )
    return fs, g, h, dec


def test_s01_only_primary_user_visible() -> None:
    ft, gz, gs, pe = _make_stack()
    for i in range(6):
        _, _, _, dec = _step(ft, gz, gs, pe, i * 0.2, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
        assert dec.state == ProtectionState.MONITORING
        assert dec.action == ProtectionAction.NONE


def test_s02_second_person_enters_view() -> None:
    ft, gz, gs, pe = _make_stack()
    _step(ft, gz, gs, pe, 0.1, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    _step(ft, gz, gs, pe, 0.3, faces=(make_face(0.50, 0.48), make_face(0.78, 0.45)), pose=HeadPose(0.0, 0.0, 0.0))
    _step(ft, gz, gs, pe, 0.5, faces=(make_face(0.50, 0.48), make_face(0.78, 0.45)), pose=HeadPose(0.0, 0.0, 0.0))
    _, _, _, dec = _step(ft, gz, gs, pe, 0.8, faces=(make_face(0.50, 0.48), make_face(0.78, 0.45)), pose=HeadPose(0.0, 0.0, 0.0))
    assert dec.state == ProtectionState.PROTECTION_ACTIVE
    assert dec.action == ProtectionAction.OVERLAY
    assert dec.reason == ThreatReason.EXTRA_FACE


def test_s03_second_face_appears_briefly_no_false_trigger() -> None:
    ft, gz, gs, pe = _make_stack()
    _step(ft, gz, gs, pe, 0.1, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    # Single brief frame (< extra_face_confirm_frames=2) must NOT trigger overlay
    _step(ft, gz, gs, pe, 0.2, faces=(make_face(0.50, 0.48), make_face(0.80, 0.45)), pose=HeadPose(0.0, 0.0, 0.0))
    _, _, _, dec = _step(ft, gz, gs, pe, 0.3, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    assert dec.state == ProtectionState.MONITORING


def test_s04_primary_user_temporarily_disappears_grace_then_protect() -> None:
    ft, gz, gs, pe = _make_stack()
    _step(ft, gz, gs, pe, 0.0, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    # 0.5s gone -> GRACE, no protection yet
    fs_g, _, _, dec_g = _step(ft, gz, gs, pe, 0.5, faces=())
    assert fs_g.absence_confirmed is False
    assert dec_g.state == ProtectionState.MONITORING
    # >1.0s gone -> confirmed absent -> PROTECTION_ACTIVE
    _step(ft, gz, gs, pe, 1.2, faces=())
    _, _, _, dec_p = _step(ft, gz, gs, pe, 1.5, faces=())
    assert dec_p.state == ProtectionState.PROTECTION_ACTIVE
    assert dec_p.reason == ThreatReason.PRIMARY_MISSING


@pytest.mark.parametrize(
    "pose,expected_dir",
    [
        (HeadPose(-34.0, 0.0, 0.0), GazeDirection.LOOKING_LEFT),   # S05
        (HeadPose(34.0, 0.0, 0.0), GazeDirection.LOOKING_RIGHT),   # S06
        (HeadPose(0.0, -28.0, 0.0), GazeDirection.LOOKING_DOWN),   # S07
    ],
)
def test_s05_s06_s07_s08_gaze_away_and_return(pose: HeadPose, expected_dir: GazeDirection) -> None:
    ft, gz, gs, pe = _make_stack()
    _step(ft, gz, gs, pe, 0.0, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    _step(ft, gz, gs, pe, 0.2, faces=(make_face(0.50, 0.48),), pose=pose)
    _, g_away, _, _ = _step(ft, gz, gs, pe, 1.9, faces=(make_face(0.50, 0.48),), pose=pose)
    assert g_away.direction == expected_dir
    assert g_away.looking_away_confirmed is True
    _step(ft, gz, gs, pe, 2.2, faces=(make_face(0.50, 0.48),), pose=pose)
    _, _, _, dec_susp = _step(ft, gz, gs, pe, 2.5, faces=(make_face(0.50, 0.48),), pose=pose)
    assert dec_susp.state == ProtectionState.SUSPICIOUS
    assert dec_susp.action == ProtectionAction.DIM

    # S08: Return to screen clears cleanly
    _, g_back, _, dec_back = _step(ft, gz, gs, pe, 2.8, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    assert g_back.direction == GazeDirection.LOOKING_AT_SCREEN
    assert dec_back.state == ProtectionState.MONITORING


def test_s09_palm_gesture_activates_protection(qapp: QApplication) -> None:
    ft, gz, gs, pe = _make_stack()
    ov = OverlayManager()
    sc = ScreenController()
    am = ActionManager(overlay=ov, screen=sc, lock=LockController(), windows=WindowController())
    try:
        palm = make_open_palm_hand()
        _step(ft, gz, gs, pe, 0.1, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0), hands=(palm,))
        _, _, h, dec = _step(ft, gz, gs, pe, 0.6, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0), hands=(palm,))
        assert h.instant_privacy_trigger is True
        assert dec.state == ProtectionState.PROTECTION_ACTIVE
        am.apply(dec)
        assert ov.is_visible is True
    finally:
        am.safe_shutdown()


def test_s10_s11_camera_disconnect_and_unavailable() -> None:
    # S10: disconnects mid-stream
    src = FakeCameraSource(fail_open_count=0, fail_read_after=2)
    slot = LatestFrameSlot()
    states: list[CameraState] = []
    worker = CaptureWorker(
        CameraConfig(target_fps=30, reconnect_initial_s=0.05, reconnect_max_s=0.1, consecutive_failures_to_reconnect=2),
        slot,
        source=src,
        on_status=lambda e: states.append(e.state),
    )
    worker.start()
    import time
    time.sleep(0.35)
    worker.stop(timeout=2.0)
    assert CameraState.RECONNECTING in states
    assert src.is_opened() is False

    # S11: completely unavailable webcam
    src_dead = FakeCameraSource(fail_open_count=99)
    states2: list[CameraState] = []
    worker2 = CaptureWorker(
        CameraConfig(target_fps=15, reconnect_initial_s=0.05, reconnect_max_s=0.1),
        LatestFrameSlot(),
        source=src_dead,
        on_status=lambda e: states2.append(e.state),
    )
    worker2.start()
    time.sleep(0.20)
    worker2.stop(timeout=2.0)
    assert CameraState.RECONNECTING in states2
    assert CameraState.ACTIVE not in states2


def test_s12_lighting_conditions_change_degrades_safely() -> None:
    cfg = CameraConfig()
    dark = np.full((240, 320, 3), 5, dtype=np.uint8)
    bright = np.full((240, 320, 3), 252, dtype=np.uint8)
    flat = np.full((240, 320, 3), 120, dtype=np.uint8)

    assert analyze_frame_quality(dark, cfg).quality == FrameQuality.DARK_OR_COVERED
    assert analyze_frame_quality(bright, cfg).quality == FrameQuality.OVEREXPOSED
    assert analyze_frame_quality(flat, cfg).quality == FrameQuality.FLAT_SIGNAL

    ft, gz, gs, pe = _make_stack()
    _step(ft, gz, gs, pe, 0.0, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0))
    _, g_dark, _, _ = _step(ft, gz, gs, pe, 0.3, faces=(make_face(0.50, 0.48),), pose=HeadPose(0.0, 0.0, 0.0), quality=FrameQuality.DARK_OR_COVERED)
    assert g_dark.direction == GazeDirection.UNCERTAIN


def test_s13_s14_s15_s16_s17_s18_app_lifecycle_and_tray(qapp: QApplication, tmp_path: Path) -> None:
    ctrl = AirSignController(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "airsign.db",
        enable_hardware=False,
        enable_hotkeys=False,
    )
    win = MainWindow(ctrl)
    try:
        ctrl.start()
        qapp.processEvents()

        # S13 & S14: minimize & restore cleanly toggles preview gating
        win.navigate("live")
        live_page = win._pages["live"]
        live_page.set_window_minimized(True)
        assert live_page._frame_timer.isActive() is False
        live_page.set_window_minimized(False)
        qapp.processEvents()

        # S15: Windows lock pauses monitoring; unlock resumes cleanly (BUG-004 regression!)
        ctrl.on_os_session_locked()
        assert ctrl._privacy.state == ProtectionState.PAUSED
        ctrl.on_os_session_unlocked()
        assert ctrl._privacy.state == ProtectionState.MONITORING

        # S16: Overlay creates 1 window per connected QScreen
        win._ctrl._overlay.show(reason=ThreatReason.EXTRA_FACE, message="Multi-screen test")
        assert win._ctrl._overlay.window_count == len(QApplication.screens())
        win._ctrl._overlay.hide()

        # S17: Hotkey -> manual protection -> recovery + UI settings persisted to backend
        ctrl._handle_hotkey("panic_protect")
        ctrl._tick()
        assert ctrl._privacy.state == ProtectionState.PROTECTION_ACTIVE
        ctrl._handle_hotkey("recover_dismiss")
        ctrl._tick()
        assert ctrl._privacy.state == ProtectionState.MONITORING

        # Settings update propagates live to backend
        new_cfg = replace(ctrl.config, general=replace(ctrl.config.general, notifications_enabled=False))
        ctrl.apply_config(new_cfg)
        assert ctrl.config.general.notifications_enabled is False

        # Tray pause/resume control updates app state
        ctrl.toggle_pause()
        assert ctrl._privacy.state == ProtectionState.PAUSED
        ctrl.toggle_pause()
        assert ctrl._privacy.state == ProtectionState.MONITORING

        # S18: Clean shutdown / force-close leaves zero lingering visuals
        win.quit_application()
        assert ctrl._overlay.is_visible is False
        assert ctrl._shut_down is True
    finally:
        ctrl.shutdown()
        qapp.processEvents()
