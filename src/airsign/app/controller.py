"""AirSignController — Wires live Phase 2 Vision, Phase 3 Protection, Storage, and Hotkeys.

No mock data: all metrics (faces, gaze, camera status, CPU %, duration, events)
flow directly from the real backend subsystems without blocking the Qt UI thread.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import psutil
from PySide6.QtCore import QObject, Qt, QTimer, Signal

from airsign.core.enums import (
    AppPolicyDecision,
    CalibrationStatus,
    CameraState,
    GazeDirection,
    GestureType,
    ProtectionAction,
    ProtectionState,
    ThreatReason,
)
from airsign.core.events import CalibrationProfile, CameraDeviceInfo
from airsign.core.protection_types import (
    PrivacySignalInput,
    ProtectionDecision,
    ProtectionTransition,
)
from airsign.privacy.privacy_engine import PrivacyEngine
from airsign.protection.action_manager import ActionManager
from airsign.protection.lock_controller import LockController
from airsign.protection.overlay_manager import OverlayManager
from airsign.protection.screen_controller import ScreenController
from airsign.protection.window_controller import WindowController
from airsign.storage.config_store import AppConfig, ConfigStore
from airsign.storage.sqlite_repo import ActivityRepository
from airsign.vision.camera_discovery import discover_cameras
from airsign.vision.engine import VisionEngine
from airsign.windows.hotkeys import GlobalHotkeyManager
from airsign.windows.startup import set_startup_enabled

logger = logging.getLogger("airsign.app.controller")


@dataclass(frozen=True, slots=True)
class LiveSnapshot:
    state: ProtectionState
    risk_score: float
    action: ProtectionAction
    reason: ThreatReason
    manual_latch: bool
    protection_enabled: bool
    camera_state: CameraState
    camera_name: str
    camera_fps: float
    camera_luminance: float
    camera_quality: str
    detected_faces: int
    primary_present: bool
    primary_track_state: str
    extra_face_confirmed: bool
    face_confidence: float
    gaze_direction: GazeDirection
    yaw_rel_deg: float | None
    pitch_rel_deg: float | None
    ear: float | None
    gesture: GestureType
    gesture_confidence: float
    gesture_dwell: float
    calibrated: bool
    active_app: str
    app_policy: AppPolicyDecision
    cpu_pct: float
    monitoring_seconds: float
    unread_notifications: int


class AirSignController(QObject):
    """Central runtime coordinator marshaling background events cleanly to the Qt UI thread."""

    snapshotUpdated = Signal(object)       # LiveSnapshot
    activityUpdated = Signal()
    notificationEmitted = Signal(str, str) # (title, body)
    configChanged = Signal(object)         # AppConfig
    hotkeysUpdated = Signal(object)        # dict[str, bool]
    camerasDiscovered = Signal(object)     # list[CameraDeviceInfo]
    calibrationUpdated = Signal(object)    # CalibrationProgress

    _hotkeyRaw = Signal(str)

    def __init__(
        self,
        *,
        config_path: Path | None = None,
        db_path: Path | None = None,
        enable_hardware: bool = True,
        enable_hotkeys: bool = True,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._enable_hardware = enable_hardware
        self._enable_hotkeys = enable_hotkeys

        self._config_store = ConfigStore(config_path)
        self._config: AppConfig = self._config_store.load()
        self._repo = ActivityRepository(db_path)

        # Prune stale events on launch per configured retention
        if self._config.general.retention_days > 0:
            self._repo.prune_older_than_days(self._config.general.retention_days)

        # Process metrics (real OS numbers)
        self._proc = psutil.Process(os.getpid())
        self._cpu_count = max(1, psutil.cpu_count(logical=True) or 1)
        self._proc.cpu_percent(interval=None)
        self._last_cpu_sample_ts = time.monotonic()
        self._cpu_pct = 0.0
        self._monitoring_started_ts: float | None = None
        self._accumulated_monitoring_s: float = 0.0

        # Notifications queue (in-memory for topbar bell popover)
        self._notifications: list[tuple[str, str, int]] = []
        self._unread_notifications: int = 0

        # One-shot control flags consumed on next engine tick
        self._pending_manual_protect = False
        self._pending_manual_lock = False
        self._pending_recovery = False
        self._last_app_poll_ts = 0.0
        self._cached_app_name = ""
        self._cached_app_policy = AppPolicyDecision.NORMAL
        self._last_cal_status: CalibrationStatus | None = None
        self._last_cam_state: CameraState = CameraState.DISCONNECTED
        self._last_logged_threat: tuple[ThreatReason, float] = (ThreatReason.NONE, -1e9)
        self._vision_error: str | None = None
        self._cameras: list[CameraDeviceInfo] = []
        self._shut_down = False

        # Core subsystems
        self._privacy = PrivacyEngine(self._config.privacy, on_transition=self._on_fsm_transition)
        self._overlay = OverlayManager(
            self._config.overlay,
            on_recover=self.request_recovery,
            on_lock_now=self.lock_now,
        )
        self._screen = ScreenController(self._config.dim)
        self._lock = LockController(
            allow_auto_os_lock=self._config.privacy.allow_auto_os_lock,
            cooldown_s=self._config.privacy.lock_cooldown_s,
        )
        self._windows = WindowController(self._config.window_policy)
        self._actions = ActionManager(
            overlay=self._overlay,
            screen=self._screen,
            lock=self._lock,
            windows=self._windows,
            on_notify=lambda r, msg: self._notify("Privacy Alert", msg or r.value),
        )
        self._vision: VisionEngine | None = None
        self._hotkeys = GlobalHotkeyManager(on_hotkey=self._hotkeyRaw.emit)
        self._hotkeyRaw.connect(self._handle_hotkey, Qt.ConnectionType.QueuedConnection)

        # Steady 10 Hz tick driving PrivacyEngine & UI live telemetry
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(100)
        self._tick_timer.timeout.connect(self._tick)

    @property
    def config(self) -> AppConfig:
        return self._config

    @property
    def repo(self) -> ActivityRepository:
        return self._repo

    @property
    def config_path(self) -> Path:
        return self._config_store.path

    @property
    def hotkey_status(self) -> dict[str, bool]:
        return self._hotkeys.registration_status

    @property
    def discovered_cameras(self) -> list[CameraDeviceInfo]:
        return list(self._cameras)

    @property
    def notifications(self) -> list[tuple[str, str, int]]:
        return list(self._notifications)

    @property
    def protection_enabled(self) -> bool:
        return self._privacy.state not in (ProtectionState.IDLE, ProtectionState.PAUSED)

    def start(self) -> None:
        self._record_event("SYSTEM", "INFO", "START", "AirSign desktop session started")
        if self._enable_hotkeys:
            self._register_hotkeys()

        if self._enable_hardware:
            self._start_vision_engine()
            self.refresh_cameras_async()

        if self._config.general.auto_arm_on_startup:
            self.set_protection_enabled(True)
        self._tick_timer.start()

    def _start_vision_engine(self) -> None:
        try:
            self._vision = VisionEngine(
                self._config.vision,
                enable_preview=not self._config.general.hide_preview_by_default,
            )
            self._vision.start()
            self._vision_error = None
        except Exception as exc:
            self._vision_error = f"Vision init failed: {exc}"
            logger.exception("Failed to start VisionEngine: %s", exc)
            self._record_event("SYSTEM", "CRITICAL", "ERROR", self._vision_error)
            self._notify("Camera / AI Error", str(exc))

    def _register_hotkeys(self) -> None:
        self._hotkeys.stop()
        hk = self._config.hotkeys
        self._hotkeys = GlobalHotkeyManager(on_hotkey=self._hotkeyRaw.emit)
        self._hotkeys.bind("panic_protect", hk.panic_protect)
        self._hotkeys.bind("recover_dismiss", hk.recover_dismiss)
        self._hotkeys.bind("manual_lock", hk.manual_lock)
        self._hotkeys.bind("toggle_pause", hk.toggle_pause)
        status = self._hotkeys.start()
        self.hotkeysUpdated.emit(status)
        conflicts = [k for k, ok in status.items() if not ok]
        if conflicts:
            self._notify("Hotkey Conflict", f"Could not register: {', '.join(conflicts)}")

    def refresh_cameras_async(self) -> None:
        """Discover webcams off the UI thread without disrupting the active stream."""
        active_idx = None
        if self._vision is not None:
            st = self._vision.get_camera_status()
            if st is not None and st.state == CameraState.ACTIVE:
                active_idx = st.device_index

        def _scan() -> None:
            cams = discover_cameras(max_probe=4, active_index=active_idx)
            self._cameras = cams
            self.camerasDiscovered.emit(cams)

        threading.Thread(target=_scan, name="AirSign-CamScan", daemon=True).start()

    def set_live_preview_enabled(self, enabled: bool) -> None:
        if self._vision is not None:
            self._vision.set_preview_enabled(enabled)

    def get_preview_frame_and_analysis(self) -> tuple[Any, Any]:
        if self._vision is None:
            return None, None
        pkt = self._vision.get_preview_frame()
        analysis = self._vision.get_latest_analysis()
        return (pkt.frame if pkt is not None else None), analysis

    def set_protection_enabled(self, enabled: bool) -> None:
        now = time.monotonic()
        if enabled:
            if self._monitoring_started_ts is None:
                self._monitoring_started_ts = now
            self._privacy.start(now)
            self._record_event("SECURITY", "INFO", "ARM", "Privacy protection monitoring enabled")
            self._notify("Shield Armed", "AirSign is actively monitoring.")
        else:
            if self._monitoring_started_ts is not None:
                self._accumulated_monitoring_s += max(0.0, now - self._monitoring_started_ts)
                self._monitoring_started_ts = None
            self._privacy.stop(now)
            self._actions.clear_all_visuals()
            self._record_event("SECURITY", "INFO", "DISARM", "Privacy protection monitoring turned off")
            self._notify("Shield Disabled", "Monitoring paused.")

    def pause_monitoring(self) -> None:
        now = time.monotonic()
        if self._monitoring_started_ts is not None:
            self._accumulated_monitoring_s += max(0.0, now - self._monitoring_started_ts)
            self._monitoring_started_ts = None
        self._privacy.pause(now, ThreatReason.NONE)
        self._actions.clear_all_visuals()
        self._record_event("SECURITY", "INFO", "PAUSE", "Monitoring paused by user")
        self._notify("Monitoring Paused", "Automatic detection suspended.")

    def resume_monitoring(self) -> None:
        now = time.monotonic()
        if self._monitoring_started_ts is None:
            self._monitoring_started_ts = now
        self._privacy.resume(now)
        self._record_event("SECURITY", "INFO", "RESUME", "Monitoring resumed by user")

    def toggle_pause(self) -> None:
        if self._privacy.state == ProtectionState.PAUSED:
            self.resume_monitoring()
        else:
            self.pause_monitoring()

    def on_os_session_locked(self) -> None:
        """Pause camera & monitoring cleanly when Windows locks (Win+L / LockWorkStation)."""
        if self._vision is not None:
            self._vision.pause_capture()
        self._actions.clear_all_visuals()
        self._privacy.pause(time.monotonic(), ThreatReason.NONE)
        self._record_event("SYSTEM", "INFO", "OS_LOCKED", "Windows session locked — webcam paused")

    def on_os_session_unlocked(self) -> None:
        """Resume camera & monitoring cleanly after Windows unlock."""
        if self._vision is not None:
            self._vision.resume_capture()
        if self._config.general.auto_arm_on_startup:
            self._privacy.resume(time.monotonic())
        self._record_event("SYSTEM", "INFO", "OS_UNLOCKED", "Windows session unlocked — webcam resumed")

    def trigger_manual_protect(self) -> None:
        self._pending_manual_protect = True
        self._record_event("SECURITY", "MEDIUM", "MANUAL_PROTECT", "Manual privacy shield activated")

    def request_recovery(self) -> None:
        self._pending_recovery = True
        self._record_event("SECURITY", "INFO", "RECOVER", "Protection dismissed / recovered by user")

    def lock_now(self) -> None:
        self._pending_manual_lock = True
        self._record_event("SECURITY", "HIGH", "LOCK_OS", "Manual Windows lock requested")

    def start_calibration(self) -> None:
        if self._vision is None:
            self._notify("Calibration Unavailable", "Camera/Vision engine is not active.")
            return
        prog = self._vision.start_calibration()
        self._last_cal_status = prog.status
        self.calibrationUpdated.emit(prog)
        self._record_event("CALIBRATION", "INFO", "START", "Primary user calibration started")

    def reset_calibration(self) -> None:
        fresh_cal = CalibrationProfile()
        updated_vision = replace(self._config.vision, calibration=fresh_cal)
        self.apply_config(replace(self._config, vision=updated_vision))
        if self._vision is not None:
            self._vision.apply_calibration(fresh_cal)
        self._record_event("CALIBRATION", "INFO", "RESET", "Primary user calibration cleared")

    def apply_config(self, new_cfg: AppConfig, *, reregister_hotkeys: bool = False) -> None:
        prev_hk = self._config.hotkeys
        prev_startup = self._config.general.launch_at_startup
        self._config = new_cfg
        self._config_store.save(new_cfg)

        # Synchronize live backends cleanly
        self._privacy.update_config(self._effective_privacy_config(new_cfg))
        self._overlay.update_config(new_cfg.overlay)
        self._screen.update_config(new_cfg.dim)
        self._lock.set_allow_auto_os_lock(new_cfg.privacy.allow_auto_os_lock)
        self._windows.update_config(new_cfg.window_policy)
        if self._vision is not None:
            self._vision.update_config(new_cfg.vision)
        if (reregister_hotkeys or new_cfg.hotkeys != prev_hk) and self._enable_hotkeys:
            self._register_hotkeys()
        if new_cfg.general.launch_at_startup != prev_startup:
            set_startup_enabled(new_cfg.general.launch_at_startup)

        self.configChanged.emit(new_cfg)

    def _effective_privacy_config(self, cfg: AppConfig):
        """Honor UI overlay/dimming master toggles safely."""
        def _resolve(action: ProtectionAction) -> ProtectionAction:
            if action == ProtectionAction.OVERLAY and not cfg.general.overlay_enabled:
                return ProtectionAction.DIM if cfg.general.dimming_enabled else ProtectionAction.NOTIFY
            if action == ProtectionAction.DIM and not cfg.general.dimming_enabled:
                return ProtectionAction.NOTIFY
            return action

        p = cfg.privacy
        return replace(
            p,
            action_suspicious=_resolve(p.action_suspicious),
            action_extra_face=_resolve(p.action_extra_face),
            action_primary_missing=_resolve(p.action_primary_missing),
            action_looking_away=_resolve(p.action_looking_away),
            action_palm_gesture=_resolve(p.action_palm_gesture),
            action_manual_protect=_resolve(p.action_manual_protect),
        )

    def mark_notifications_read(self) -> None:
        self._unread_notifications = 0

    def _notify(self, title: str, body: str) -> None:
        self._notifications.insert(0, (title, body, int(time.time() * 1000)))
        self._notifications = self._notifications[:25]
        self._unread_notifications += 1
        if self._config.general.notifications_enabled:
            self.notificationEmitted.emit(title, body)

    def _record_event(self, category: str, threat_level: str, action: str, description: str) -> None:
        try:
            self._repo.record(category=category, threat_level=threat_level, action=action, description=description)
            self.activityUpdated.emit()
        except Exception as exc:
            logger.debug("Failed to record activity event: %s", exc)

    def _on_fsm_transition(self, evt: ProtectionTransition) -> None:
        level = "INFO"
        if evt.new_state == ProtectionState.SUSPICIOUS:
            level = "MEDIUM"
        elif evt.new_state == ProtectionState.PROTECTION_ACTIVE:
            level = "HIGH"
        elif evt.new_state == ProtectionState.ERROR:
            level = "CRITICAL"
        self._record_event(
            "SECURITY",
            level,
            evt.new_state.value,
            f"{evt.prev_state.value} → {evt.new_state.value} ({evt.reason.value}, risk {evt.risk_score:.0f})",
        )

    def _handle_hotkey(self, action_id: str) -> None:
        if action_id == "panic_protect":
            self.trigger_manual_protect()
        elif action_id == "recover_dismiss":
            self.request_recovery()
        elif action_id == "manual_lock":
            self.lock_now()
        elif action_id == "toggle_pause":
            self.toggle_pause()

    def _tick(self) -> None:
        if self._shut_down:
            return
        now = time.monotonic()

        # Sample real process CPU% once per second (normalized to logical cores)
        if (now - self._last_cpu_sample_ts) >= 1.0:
            self._last_cpu_sample_ts = now
            self._cpu_pct = round(self._proc.cpu_percent(interval=None) / self._cpu_count, 1)

        # Poll active foreground app policy at 2 Hz
        if (now - self._last_app_poll_ts) >= 0.5:
            self._last_app_poll_ts = now
            pol, app = self._windows.evaluate_policy()
            self._cached_app_policy = pol
            self._cached_app_name = app.process_name if app else ""

        analysis = self._vision.get_latest_analysis() if self._vision is not None else None
        cam_status = self._vision.get_camera_status() if self._vision is not None else None
        cal_prog = self._vision.get_calibration_progress() if self._vision is not None else None

        # Forward calibration transitions & auto-persist completed calibration
        if cal_prog is not None and cal_prog.status != self._last_cal_status:
            self._last_cal_status = cal_prog.status
            self.calibrationUpdated.emit(cal_prog)
            if cal_prog.status == CalibrationStatus.COMPLETED and cal_prog.profile is not None:
                updated_vision = replace(self._config.vision, calibration=cal_prog.profile)
                self._config = replace(self._config, vision=updated_vision)
                self._config_store.save(self._config)
                self.configChanged.emit(self._config)
                self._record_event(
                    "CALIBRATION",
                    "INFO",
                    "COMPLETED",
                    f"Calibrated primary user (light={cal_prog.profile.lighting_condition.value}, align={cal_prog.profile.camera_alignment_hint})",
                )
                self._notify("Calibration Complete", "Primary user and neutral gaze baseline saved.")
            elif cal_prog.status == CalibrationStatus.FAILED:
                self._record_event("CALIBRATION", "LOW", "FAILED", cal_prog.message)

        cam_state = cam_status.state if cam_status is not None else (CameraState.ERROR if self._vision_error else CameraState.DISCONNECTED)
        if cam_state != self._last_cam_state:
            self._last_cam_state = cam_state
            if cam_state == CameraState.RECONNECTING:
                self._record_event("SYSTEM", "MEDIUM", "CAMERA_LOST", "Webcam disconnected — attempting recovery")
            elif cam_state == CameraState.ACTIVE:
                self._record_event("SYSTEM", "INFO", "CAMERA_OK", "Webcam stream active")

        cam_connected = (not self._enable_hardware) or (cam_state in (CameraState.ACTIVE, CameraState.CONNECTING))

        # Consume one-shot control requests
        manual_protect = self._pending_manual_protect
        manual_lock = self._pending_manual_lock
        recovery = self._pending_recovery
        self._pending_manual_protect = False
        self._pending_manual_lock = False
        self._pending_recovery = False

        # Build signal snapshot for PrivacyEngine
        extra_face = False
        primary_missing = False
        looking_away = False
        looking_at_screen = False
        palm_triggered = False
        detected_faces = 0
        primary_present = False
        primary_track_state = "UNCALIBRATED"
        face_conf = 0.0
        gaze_dir = GazeDirection.UNCERTAIN
        yaw_rel = None
        pitch_rel = None
        ear = None
        gesture = GestureType.NONE
        gesture_conf = 0.0
        gesture_dwell = 0.0
        calibrated = self._config.vision.calibration.calibrated

        if analysis is not None:
            fs = analysis.face_signal
            gs = analysis.gaze_signal
            hs = analysis.gesture_signal

            extra_face = fs.extra_face_confirmed
            primary_missing = fs.absence_confirmed
            looking_away = gs.looking_away_confirmed
            looking_at_screen = gs.direction == GazeDirection.LOOKING_AT_SCREEN
            palm_triggered = hs.instant_privacy_trigger
            detected_faces = fs.all_detected_count
            primary_present = fs.primary_present
            primary_track_state = fs.state.value
            face_conf = fs.primary_face.confidence if fs.primary_face else (
                fs.extra_faces[0].confidence if fs.extra_faces else 0.0
            )
            gaze_dir = gs.direction
            yaw_rel = gs.yaw_rel_deg
            pitch_rel = gs.pitch_rel_deg
            ear = gs.eye_openness_ear
            gesture = hs.gesture
            gesture_conf = hs.confidence
            gesture_dwell = hs.dwell_progress
            calibrated = fs.calibrated

            if palm_triggered:
                self._record_event("GESTURE", "MEDIUM", "PALM_TRIGGER", f"Open-palm gesture triggered shield (conf {gesture_conf:.2f})")

        # Only feed camera_connected=False if protection engine should react
        sig = PrivacySignalInput(
            ts_mono=now,
            extra_face_detected=extra_face,
            primary_face_missing=primary_missing,
            looking_away=looking_away,
            looking_at_screen=looking_at_screen,
            palm_gesture_triggered=palm_triggered,
            manual_hotkey_triggered=manual_protect,
            manual_lock_requested=manual_lock,
            recovery_requested=recovery,
            camera_connected=cam_connected,
            error_message=self._vision_error,
            active_app_process=self._cached_app_name or None,
            app_policy_decision=self._cached_app_policy,
        )
        decision: ProtectionDecision = self._privacy.process(sig)
        self._actions.apply(decision)

        # Compute real active monitoring duration
        mon_s = self._accumulated_monitoring_s
        if self._monitoring_started_ts is not None and self.protection_enabled:
            mon_s += max(0.0, now - self._monitoring_started_ts)

        snap = LiveSnapshot(
            state=decision.state,
            risk_score=decision.risk_score,
            action=decision.action,
            reason=decision.reason,
            manual_latch=decision.manual_latch,
            protection_enabled=self.protection_enabled,
            camera_state=cam_state,
            camera_name=cam_status.device_name if cam_status else self._config.vision.camera.device_name or "Default Camera",
            camera_fps=cam_status.actual_fps if cam_status else 0.0,
            camera_luminance=cam_status.mean_luminance if cam_status else 0.0,
            camera_quality=cam_status.quality.value if cam_status else "—",
            detected_faces=detected_faces,
            primary_present=primary_present,
            primary_track_state=primary_track_state,
            extra_face_confirmed=extra_face,
            face_confidence=face_conf,
            gaze_direction=gaze_dir,
            yaw_rel_deg=yaw_rel,
            pitch_rel_deg=pitch_rel,
            ear=ear,
            gesture=gesture,
            gesture_confidence=gesture_conf,
            gesture_dwell=gesture_dwell,
            calibrated=calibrated,
            active_app=self._cached_app_name,
            app_policy=self._cached_app_policy,
            cpu_pct=self._cpu_pct,
            monitoring_seconds=mon_s,
            unread_notifications=self._unread_notifications,
        )
        self.snapshotUpdated.emit(snap)

    def shutdown(self) -> None:
        if self._shut_down:
            return
        self._shut_down = True
        self._tick_timer.stop()
        self._hotkeys.stop()
        self._actions.safe_shutdown()
        if self._vision is not None:
            self._vision.stop()
            self._vision = None
        self._privacy.stop(time.monotonic())
        self._record_event("SYSTEM", "INFO", "EXIT", "AirSign exited cleanly")
        self._repo.close()
        logger.info("AirSignController shutdown complete")
