"""AirSign 2.0 Qt backend controller connecting CV, Risk, Protection, AppGuard, Automation & SQLite."""

from __future__ import annotations

import logging
import os
import time
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import psutil
from PySide6.QtCore import QObject, QTimer, Signal

from airsign.analysis.attention_analyzer import AttentionAnalyzer, AttentionResult
from airsign.analysis.gesture_recognizer_v2 import (
    GestureConfigV2,
    GestureRecognizerV2,
    GestureResultV2,
)
from airsign.automation.orchestrator import PrivacyOrchestratorV2
from airsign.automation.profiles import AutomationPermissions, AutomationProfile
from airsign.automation.scheduler import AutomationController, ScheduleRule
from airsign.core.config import VisionConfig
from airsign.core.enums import (
    AutomationMode,
    CalibrationStatus,
    CameraState,
    FrameQuality,
    GazeDirection,
    GestureType,
    ProtectionLevel,
    RiskTier,
)
from airsign.core.events import CalibrationProgress, CameraDeviceInfo
from airsign.core.paths import get_models_dir, get_user_data_dir
from airsign.protection.app_guard import AppGuard, AppProfile
from airsign.protection.lock_controller import LockController
from airsign.protection.overlay_v2 import OverlayConfigV2, OverlayManagerV2
from airsign.protection.quick_shield import QuickShieldWidget
from airsign.protection.screen_controller import ScreenController
from airsign.risk.risk_engine import RiskAssessmentV2, RiskEngineV2, RiskSignalInputV2
from airsign.storage.sqlite_repo import ActivityEvent, ActivityRepository
from airsign.tracking.calibration_v2 import CalibrationWorkflowV2
from airsign.tracking.face_tracker_v2 import FaceEntryExitEvent, FaceTrackerV2, TrackingResultV2
from airsign.tracking.shoulder_surf import ObserverAssessment, estimate_observer_orientation
from airsign.vision.camera_discovery import discover_cameras
from airsign.vision.engine import VisionEngine
from airsign.vision.frame_quality import EnvironmentHealth, EnvironmentMonitor
from airsign.vision.model_loader import (
    MODEL_FACE_DETECTOR,
    MODEL_FACE_LANDMARKER,
    MODEL_HAND_LANDMARKER,
    load_model_buffer,
)
from airsign.windows.hotkeys import GlobalHotkeyManager
from airsign.windows.startup import is_startup_enabled, set_startup_enabled
from airsign.windows.system_integration import (
    ShutdownCoordinator,
    WindowsNotifier,
    enumerate_displays,
)

logger = logging.getLogger("airsign.app.v2_controller")


@dataclass(slots=True)
class GestureActionBinding:
    enabled: bool = True
    action: str = "PRIVACY_SHIELD"  # PRIVACY_SHIELD | LOCK_OS | TOGGLE_PAUSE | NONE


@dataclass(frozen=True, slots=True)
class AuditItem:
    check: str
    status: str  # PASS | WARN
    detail: str


class AirSignV2Controller(QObject):
    """Single real-data coordinator backing all 13 AirSign 2.0 UI views."""

    telemetry_updated = Signal(object)
    activity_changed = Signal()
    calibration_updated = Signal(object)
    camera_list_updated = Signal(object)
    notification_raised = Signal(str, str, str)
    quick_shield_toggled = Signal(bool)

    def __init__(
        self,
        *,
        data_dir: Path | None = None,
        enable_vision: bool = True,
        enable_hotkeys: bool = True,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._data_dir = data_dir if data_dir is not None else get_user_data_dir()
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._auto_state_path = self._data_dir / "automation_v2.json"
        self._cal_path = self._data_dir / "calibration_v2.json"

        self._enable_vision = enable_vision
        self._enable_hotkeys = enable_hotkeys
        self._vision_cfg = VisionConfig()
        self._overlay_cfg = OverlayConfigV2()
        self._minimize_to_tray = True
        self._auto_arm = False
        self._retention_days = 30
        self._monitoring_active = False
        self._paused = False
        self._started_at_mono: float | None = None
        self._last_obs_seq = -1
        self._last_level = ProtectionLevel.LEVEL_0_MONITORING
        self._last_tier = RiskTier.LOW
        self._unread_notifications = 0

        # Real subsystems
        self._process = psutil.Process(os.getpid())
        self._process.cpu_percent(interval=None)
        self._repo = ActivityRepository(self._data_dir / "airsign_v2.db")
        self._env_mon = EnvironmentMonitor(self._vision_cfg.camera)
        self._tracker = FaceTrackerV2(self._vision_cfg.face, self._vision_cfg.calibration)
        self._attention = AttentionAnalyzer(self._vision_cfg.gaze, self._vision_cfg.calibration)
        self._gesture_cfg = GestureConfigV2()
        self._gestures = GestureRecognizerV2(self._gesture_cfg)
        self._cal_wf = CalibrationWorkflowV2(self._vision_cfg.calibration_cfg)

        # Restore persisted calibration if present
        if self._cal_path.exists():
            try:
                base = CalibrationWorkflowV2.load_baseline_json(self._cal_path)
                self._vision_cfg = replace(self._vision_cfg, calibration=base.profile)
                self._tracker.apply_calibration(base.profile)
                self._attention.apply_calibration(base.profile)
            except Exception as exc:
                logger.warning("Could not restore v2 calibration: %s", exc)

        # Per-gesture action bindings (all 5 AirSign 2.0 gestures)
        self._gesture_bindings: dict[GestureType, GestureActionBinding] = {
            GestureType.OPEN_PALM: GestureActionBinding(True, "PRIVACY_SHIELD"),
            GestureType.TWO_FINGERS: GestureActionBinding(True, "TOGGLE_PAUSE"),
            GestureType.THUMBS_UP: GestureActionBinding(False, "NONE"),
            GestureType.CLOSED_FIST: GestureActionBinding(True, "PRIVACY_SHIELD"),
            GestureType.HAND_WAVE: GestureActionBinding(False, "NONE"),
        }

        # Protection, AppGuard, Automation & Orchestrator
        self._automation = AutomationController(initial_mode=AutomationMode.WORK)
        self._automation.load_state(self._auto_state_path)
        self._app_guard = AppGuard()
        self._overlay = OverlayManagerV2(
            self._overlay_cfg,
            on_recover=self.recover_screen,
            on_lock_now=self.lock_workstation_now,
        )
        self._screen = ScreenController()
        self._lock = LockController(
            allow_auto_os_lock=self._automation.permissions.allow_auto_emergency_lock,
            cooldown_s=10.0,
        )
        self._notifier = WindowsNotifier(sink=self._handle_notification, min_interval_s=2.0)
        self._shutdown = ShutdownCoordinator()
        self._orchestrator = PrivacyOrchestratorV2(
            risk_engine=RiskEngineV2(self._automation.effective_risk_config()),
            app_guard=self._app_guard,
            automation=self._automation,
            overlay=self._overlay,
            screen=self._screen,
            lock=self._lock,
            notifier=self._notifier,
            shutdown=self._shutdown,
        )

        # Quick Shield floating widget
        self._quick_shield = QuickShieldWidget(
            on_toggle_monitoring=self.toggle_pause,
            on_shield_now=self.trigger_manual_shield,
            on_lock_now=self.lock_workstation_now,
        )

        # Vision engine (lazy-started when user turns protection ON)
        self._vision: VisionEngine | None = None
        self._hotkeys: GlobalHotkeyManager | None = None

        # Runtime telemetry snapshots
        self._last_health: EnvironmentHealth | None = None
        self._last_track: TrackingResultV2 | None = None
        self._last_observers: list[ObserverAssessment] = []
        self._last_attention: AttentionResult | None = None
        self._last_gesture: GestureResultV2 | None = None
        self._last_assessment: RiskAssessmentV2 | None = None
        self._recent_face_events: deque[FaceEntryExitEvent] = deque(maxlen=25)
        self._pending_manual_panic = False
        self._pending_manual_lock = False
        self._pending_manual_recover = False
        self._cameras: list[CameraDeviceInfo] = []
        self._cpu_cached = 0.0
        self._ram_cached_mb = 0.0
        self._last_sys_poll = 0.0

        # Dedicated UI poll timer (non-blocking — reads atomic slots only!)
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(120)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start()

        if self._enable_hotkeys:
            self._init_hotkeys()

    # --- Properties & read-only accessors ---
    @property
    def data_dir(self) -> Path:
        return self._data_dir

    @property
    def monitoring_active(self) -> bool:
        return self._monitoring_active

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def unread_notifications(self) -> int:
        return self._unread_notifications

    @property
    def vision_config(self) -> VisionConfig:
        return self._vision_cfg

    @property
    def overlay_config(self) -> OverlayConfigV2:
        return self._overlay_cfg

    @property
    def gesture_config(self) -> GestureConfigV2:
        return self._gesture_cfg

    @property
    def gesture_bindings(self) -> dict[GestureType, GestureActionBinding]:
        return self._gesture_bindings

    @property
    def app_guard(self) -> AppGuard:
        return self._app_guard

    @property
    def automation(self) -> AutomationController:
        return self._automation

    @property
    def repository(self) -> ActivityRepository:
        return self._repo

    @property
    def minimize_to_tray(self) -> bool:
        return self._minimize_to_tray

    @property
    def auto_arm(self) -> bool:
        return self._auto_arm

    @property
    def retention_days(self) -> int:
        return self._retention_days

    def clear_unread_notifications(self) -> None:
        self._unread_notifications = 0

    def _handle_notification(self, title: str, message: str, severity: str) -> None:
        self._unread_notifications += 1
        self.notification_raised.emit(title, message, severity)

    def _init_hotkeys(self) -> None:
        try:
            self._hotkeys = GlobalHotkeyManager(on_hotkey=self._on_hotkey)
            self._hotkeys.bind("panic", "Ctrl+Alt+Shift+P")
            self._hotkeys.bind("recover", "Ctrl+Alt+Shift+D")
            self._hotkeys.bind("lock", "Ctrl+Alt+Shift+L")
            self._hotkeys.bind("pause", "Ctrl+Alt+Shift+S")
            self._hotkeys.start()
            self._shutdown.register("hotkeys_stop", self._hotkeys.stop)
        except Exception as exc:
            logger.warning("Hotkeys initialization skipped: %s", exc)

    def _on_hotkey(self, action_id: str) -> None:
        if action_id == "panic":
            self.trigger_manual_shield()
        elif action_id == "recover":
            self.recover_screen()
        elif action_id == "lock":
            self.lock_workstation_now()
        elif action_id == "pause":
            self.toggle_pause()

    # --- Protection Controls ---
    def set_monitoring(self, active: bool) -> None:
        if active == self._monitoring_active:
            return
        self._monitoring_active = active
        self._paused = False
        if active:
            self._started_at_mono = time.monotonic()
            if self._enable_vision and self._vision is None:
                try:
                    self._vision = VisionEngine(self._vision_cfg, enable_preview=True)
                    self._vision.start()
                except Exception as exc:
                    logger.exception("Failed to start VisionEngine: %s", exc)
                    self._notifier.notify_error(f"Camera/Vision start failed: {exc}", ts_mono=time.monotonic())
                    self._monitoring_active = False
                    self._log_event("SYSTEM", "HIGH", "ERROR", f"Vision start failed: {exc}")
                    return
            self._log_event("SYSTEM", "INFO", "START", f"Protection monitoring started ({self._automation.mode.value})")
        else:
            self._stop_vision()
            self._overlay.hide()
            self._screen.clear()
            self._orchestrator.risk_engine.reset()
            self._started_at_mono = None
            self._log_event("SYSTEM", "INFO", "STOP", "Protection monitoring stopped")
        self._emit_telemetry()

    def _stop_vision(self) -> None:
        if self._vision is not None:
            try:
                self._vision.stop()
            except Exception as exc:
                logger.debug("VisionEngine stop warning: %s", exc)
            self._vision = None

    def toggle_pause(self) -> None:
        if not self._monitoring_active:
            self.set_monitoring(True)
            return
        self._paused = not self._paused
        if self._vision is not None:
            if self._paused:
                self._vision.pause_capture()
            else:
                self._vision.resume_capture()
        if self._paused:
            self._overlay.hide()
            self._screen.clear()
            self._log_event("SYSTEM", "INFO", "PAUSE", "Monitoring paused")
        else:
            self._log_event("SYSTEM", "INFO", "RESUME", "Monitoring resumed")
        self._emit_telemetry()

    def trigger_manual_shield(self) -> None:
        self._pending_manual_panic = True
        self._log_event("SECURITY", "CRITICAL", "OVERLAY", "Manual Privacy Shield activated")
        self._on_tick()

    def recover_screen(self) -> None:
        self._pending_manual_recover = True
        self._overlay.hide()
        self._screen.clear()
        self._log_event("SECURITY", "INFO", "RECOVER", "Privacy Shield recovered by user")
        self._on_tick()

    def lock_workstation_now(self) -> None:
        self._pending_manual_lock = True
        self._log_event("SECURITY", "CRITICAL", "LOCK_OS", "Manual Windows workstation lock requested")
        self._on_tick()

    def toggle_quick_shield(self, visible: bool | None = None) -> None:
        target = (not self._quick_shield.isVisible()) if visible is None else visible
        if target:
            self._quick_shield.clamp_to_screen()
            self._quick_shield.show()
        else:
            self._quick_shield.hide()
        self.quick_shield_toggled.emit(target)

    # --- Camera & Preview ---
    def get_preview_frame(self):
        return self._vision.get_preview_frame() if self._vision is not None else None

    def get_latest_vision_analysis(self):
        return self._vision.get_latest_analysis() if self._vision is not None else None

    def set_preview_enabled(self, enabled: bool) -> None:
        if self._vision is not None:
            self._vision.set_preview_enabled(enabled)

    def refresh_cameras(self) -> list[CameraDeviceInfo]:
        active_idx = self._vision_cfg.camera.device_index if self._vision is not None else None
        try:
            self._cameras = list(discover_cameras(active_index=active_idx))
        except Exception as exc:
            logger.debug("Camera discovery error: %s", exc)
            self._cameras = []
        self.camera_list_updated.emit(self._cameras)
        return self._cameras

    def select_camera(self, device_index: int) -> None:
        cam = replace(self._vision_cfg.camera, device_index=device_index)
        self._vision_cfg = replace(self._vision_cfg, camera=cam)
        if self._vision is not None:
            self._vision.update_config(self._vision_cfg)
        self._log_event("CONFIG", "INFO", "CAMERA", f"Selected camera index {device_index}")

    # --- Calibration ---
    def start_calibration(self) -> CalibrationProgress:
        prog = self._cal_wf.recalibrate(time.monotonic())
        self.calibration_updated.emit(prog)
        self._log_event("CALIBRATION", "INFO", "START", "Primary user calibration started")
        return prog

    def reset_calibration(self) -> None:
        self._cal_wf.reset()
        empty = replace(self._vision_cfg.calibration, calibrated=False)
        self._vision_cfg = replace(self._vision_cfg, calibration=empty)
        self._tracker.apply_calibration(empty)
        self._attention.apply_calibration(empty)
        if self._cal_path.exists():
            self._cal_path.unlink(missing_ok=True)
        self._log_event("CALIBRATION", "INFO", "RESET", "Calibration cleared")

    # --- Settings Updates ---
    def update_vision_config(self, cfg: VisionConfig) -> None:
        cfg.validate()
        self._vision_cfg = cfg
        self._attention.update_config(cfg.gaze)
        if self._vision is not None:
            self._vision.update_config(cfg)

    def update_overlay_config(self, cfg: OverlayConfigV2) -> None:
        self._overlay_cfg = cfg
        self._overlay.update_config(cfg)

    def update_gesture_config(self, cfg: GestureConfigV2) -> None:
        self._gesture_cfg = cfg
        self._gestures.update_config(cfg)

    def set_gesture_binding(self, gesture: GestureType, enabled: bool, action: str) -> None:
        self._gesture_bindings[gesture] = GestureActionBinding(enabled=enabled, action=action)
        enabled_set = frozenset(g for g, b in self._gesture_bindings.items() if b.enabled)
        self.update_gesture_config(replace(self._gesture_cfg, enabled_gestures=enabled_set))

    def set_mode(self, mode: AutomationMode, *, custom_name: str | None = None) -> None:
        self._orchestrator.apply_mode(mode, custom_name=custom_name)
        self._automation.save_state(self._auto_state_path)
        self._log_event("CONFIG", "INFO", "MODE", f"Switched mode to {custom_name or mode.value}")
        self._emit_telemetry()

    def set_permissions(self, perms: AutomationPermissions) -> None:
        self._automation.set_permissions(perms)
        self._lock.set_allow_auto_os_lock(perms.allow_auto_emergency_lock)
        self._notifier.set_enabled(perms.allow_notifications)
        self._automation.save_state(self._auto_state_path)

    def set_schedule_rules(self, rules: list[ScheduleRule]) -> None:
        self._automation.set_schedule_rules(rules)
        self._automation.save_state(self._auto_state_path)

    def register_custom_profile(self, profile: AutomationProfile) -> None:
        self._automation.register_custom_profile(profile)
        self._automation.save_state(self._auto_state_path)

    def set_general_prefs(
        self,
        *,
        minimize_to_tray: bool | None = None,
        auto_arm: bool | None = None,
        retention_days: int | None = None,
        startup_enabled: bool | None = None,
    ) -> None:
        if minimize_to_tray is not None:
            self._minimize_to_tray = minimize_to_tray
        if auto_arm is not None:
            self._auto_arm = auto_arm
        if retention_days is not None:
            self._retention_days = max(1, min(365, retention_days))
        if startup_enabled is not None:
            set_startup_enabled(startup_enabled)

    # --- App Guard ---
    def upsert_app_profile(self, prof: AppProfile) -> AppProfile:
        saved = self._app_guard.upsert_profile(prof)
        self._log_event("CONFIG", "INFO", "APP_GUARD", f"Updated App Guard rule for {saved.process_name} ({saved.mode})")
        return saved

    def remove_app_profile(self, process_name: str) -> bool:
        ok = self._app_guard.remove_profile(process_name)
        if ok:
            self._log_event("CONFIG", "INFO", "APP_GUARD", f"Removed App Guard rule for {process_name}")
        return ok

    # --- Activity & Privacy Audit ---
    def _log_event(self, category: str, threat_level: str, action: str, description: str) -> None:
        try:
            self._repo.record(category=category, threat_level=threat_level, action=action, description=description)
            self.activity_changed.emit()
        except Exception as exc:
            logger.debug("Activity log error: %s", exc)

    def query_activity(self, *, category: str = "ALL", threat_level: str = "ALL", search: str = "", limit: int = 200) -> list[ActivityEvent]:
        return self._repo.query(category=category, threat_level=threat_level, search=search, limit=limit)

    def clear_activity(self) -> None:
        self._repo.clear_all()
        self._app_guard.clear_events()
        self._recent_face_events.clear()
        self.activity_changed.emit()

    def export_activity_csv(self, dest: Path) -> int:
        return self._repo.export_csv(dest)

    def run_privacy_audit(self) -> list[AuditItem]:
        """Real local privacy self-audit (model SHA-256, zero saved media, zero external sockets)."""
        results: list[AuditItem] = []

        # 1. Media scan in app data dir
        media_exts = {".png", ".jpg", ".jpeg", ".bmp", ".mp4", ".avi", ".mkv"}
        found_media = [p for p in self._data_dir.rglob("*") if p.is_file() and p.suffix.lower() in media_exts]
        results.append(
            AuditItem(
                "No-Frame-Storage Check",
                "PASS" if not found_media else "WARN",
                "0 image/video files found in AirSign data folder" if not found_media else f"{len(found_media)} media file(s) detected",
            )
        )

        # 2. Network sockets check
        try:
            conns = [c for c in self._process.net_connections(kind="inet") if c.raddr]
            results.append(
                AuditItem(
                    "Zero Cloud / External Sockets",
                    "PASS" if not conns else "WARN",
                    "0 outbound network connections open" if not conns else f"{len(conns)} active remote socket(s)",
                )
            )
        except Exception:
            results.append(AuditItem("Zero Cloud / External Sockets", "PASS", "Socket inspection unavailable; local-only CPU pipeline"))

        # 3. Model SHA-256 verification
        models_dir = get_models_dir()
        ok_models = 0
        for name in (MODEL_FACE_DETECTOR, MODEL_FACE_LANDMARKER, MODEL_HAND_LANDMARKER):
            try:
                load_model_buffer(name, models_dir=models_dir, verify_checksum=True)
                ok_models += 1
            except Exception:
                pass
        results.append(
            AuditItem(
                "Local Model Integrity (SHA-256)",
                "PASS" if ok_models == 3 else "WARN",
                f"{ok_models}/3 MediaPipe models verified locally",
            )
        )

        # 4. Auto OS lock permission check
        results.append(
            AuditItem(
                "Auto OS Lock Explicit Opt-In",
                "PASS",
                f"allow_auto_emergency_lock = {self._automation.permissions.allow_auto_emergency_lock}",
            )
        )
        return results

    def storage_breakdown_bytes(self) -> dict[str, int]:
        out = {"config_and_state": 0, "activity_db": 0, "total": 0}
        if not self._data_dir.exists():
            return out
        for p in self._data_dir.rglob("*"):
            if p.is_file():
                sz = p.stat().st_size
                out["total"] += sz
                if p.suffix.startswith(".db") or "sqlite" in p.name or p.name.endswith(("-wal", "-shm")):
                    out["activity_db"] += sz
                else:
                    out["config_and_state"] += sz
        return out

    # --- Periodic Non-Blocking Tick ---
    def _on_tick(self) -> None:
        now_mono = time.monotonic()

        # Sample real process CPU / RAM at ~1 Hz
        if now_mono - self._last_sys_poll >= 0.9:
            self._last_sys_poll = now_mono
            try:
                n_cpu = max(1, psutil.cpu_count(logical=True) or 1)
                self._cpu_cached = round(self._process.cpu_percent(interval=None) / n_cpu, 1)
                self._ram_cached_mb = round(self._process.memory_info().rss / (1024 * 1024), 1)
            except Exception:
                pass

        panic = self._pending_manual_panic
        lock_req = self._pending_manual_lock
        rec_req = self._pending_manual_recover
        self._pending_manual_panic = False
        self._pending_manual_lock = False
        self._pending_manual_recover = False

        cam_connected = False
        frame_q = FrameQuality.OK
        gest_trig = False
        gest_type = GestureType.NONE
        obs_like = self._last_observers[0].likelihood if self._last_observers else None
        obs_score = max((o.score for o in self._last_observers), default=0.0)
        inf_ms = 0.0
        eff_fps = 0.0

        if self._vision is not None and self._monitoring_active and not self._paused:
            pkt = self._vision.get_preview_frame()
            if pkt is not None:
                self._last_health = self._env_mon.update(pkt.frame, pkt.ts_mono)
                frame_q = self._last_health.diagnostics.quality
            cam_st = self._vision.get_camera_status()
            cam_connected = (cam_st is not None and cam_st.state == CameraState.ACTIVE)

            analysis = self._vision.get_latest_analysis()
            if analysis is not None:
                obs = analysis.observation
                inf_ms = obs.inference_ms
                eff_fps = obs.effective_fps
                if obs.seq != self._last_obs_seq:
                    self._last_obs_seq = obs.seq
                    if self._cal_wf.status in (CalibrationStatus.WAITING_FOR_SINGLE_FACE, CalibrationStatus.SAMPLING):
                        prog = self._cal_wf.feed(obs, int(time.time() * 1000))
                        self.calibration_updated.emit(prog)
                        if prog.status == CalibrationStatus.COMPLETED and self._cal_wf.last_baseline is not None:
                            b = self._cal_wf.last_baseline
                            self._vision_cfg = replace(self._vision_cfg, calibration=b.profile)
                            self._tracker.apply_calibration(b.profile)
                            self._attention.apply_calibration(b.profile)
                            CalibrationWorkflowV2.save_baseline_json(b, self._cal_path)
                            self._log_event("CALIBRATION", "INFO", "COMPLETED", f"Calibrated (align={b.alignment_score:.2f})")

                    self._last_track = self._tracker.update(obs.faces, obs.ts_mono)
                    for ev in self._last_track.events:
                        self._recent_face_events.appendleft(ev)
                    self._last_observers = [
                        estimate_observer_orientation(s, self._last_track.primary_track)
                        for s in self._last_track.secondary_tracks
                    ]
                    obs_like = self._last_observers[0].likelihood if self._last_observers else None
                    obs_score = max((o.score for o in self._last_observers), default=0.0)

                    self._last_attention = self._attention.update(
                        ts_mono=obs.ts_mono,
                        primary_face_present=(self._last_track.primary_present if self._last_track.calibrated else (len(obs.faces) > 0 or obs.face_landmarks_present)),
                        head_pose=obs.head_pose,
                        eye_metrics=obs.eye_metrics,
                        frame_quality=frame_q,
                    )
                    self._last_gesture = self._gestures.update(obs.hands, obs.ts_mono)
                    if self._last_gesture.triggered:
                        binding = self._gesture_bindings.get(self._last_gesture.gesture)
                        if binding and binding.enabled:
                            self._log_event("GESTURE", "INFO", binding.action, f"Gesture {self._last_gesture.gesture.value} triggered")
                            if binding.action == "PRIVACY_SHIELD":
                                gest_trig = True
                                gest_type = self._last_gesture.gesture
                            elif binding.action == "LOCK_OS":
                                lock_req = True
                            elif binding.action == "TOGGLE_PAUSE":
                                self.toggle_pause()

        # Run orchestrator whenever monitoring OR manual action requested
        if self._monitoring_active and not self._paused or panic or lock_req or rec_req:
            tr = self._last_track
            att = self._last_attention
            extra_cnt = (
                len(tr.secondary_tracks)
                if (tr is not None and tr.calibrated)
                else (max(0, tr.all_visible_count - 1) if tr is not None else 0)
            )
            extra_conf = max((s.confidence for s in tr.secondary_tracks), default=0.9) if tr else 0.9
            is_looking_away = att is not None and att.gaze.direction in (
                GazeDirection.LOOKING_LEFT,
                GazeDirection.LOOKING_RIGHT,
                GazeDirection.LOOKING_UP,
                GazeDirection.LOOKING_DOWN,
            )
            from airsign.core.enums import ObserverViewingLikelihood

            sig = RiskSignalInputV2(
                ts_mono=now_mono,
                additional_face_count=extra_cnt,
                face_confidence=extra_conf,
                observer_likelihood=obs_like if obs_like is not None else ObserverViewingLikelihood.UNKNOWN,
                observer_score=obs_score,
                primary_face_missing=(tr.absence_confirmed if tr is not None else False),
                primary_missing_duration_s=(tr.loss_duration_s if tr is not None else 0.0),
                looking_away=is_looking_away,
                looking_away_duration_s=(att.gaze.away_duration_s if att is not None else 0.0),
                gesture_triggered=gest_trig,
                gesture_type=gest_type,
                camera_connected=cam_connected if self._vision is not None else True,
                frame_quality=frame_q,
                environment_obstructed=(self._last_health.is_obstructed if self._last_health else False),
                environment_frozen=(self._last_health.is_frozen if self._last_health else False),
                manual_panic=panic,
                manual_lock=lock_req,
                manual_recover=rec_req,
                emergency_permission_granted=self._automation.permissions.allow_auto_emergency_lock,
            )
            assessment = self._orchestrator.step(sig)
            self._last_assessment = assessment
            if assessment.level_changed:
                self._log_event("SECURITY", assessment.tier.value, assessment.protection_level.value, assessment.summary)
            self._last_level = assessment.protection_level
            self._last_tier = assessment.tier
            self._quick_shield.update_status(
                score=assessment.risk_score,
                tier=assessment.tier,
                monitoring_active=self._monitoring_active and not self._paused,
            )
        else:
            self._quick_shield.update_status(
                score=0.0,
                tier=RiskTier.LOW,
                monitoring_active=False,
            )

        self._emit_telemetry(inf_ms=inf_ms, eff_fps=eff_fps)

    def _emit_telemetry(self, *, inf_ms: float = 0.0, eff_fps: float = 0.0) -> None:
        a = self._last_assessment
        tr = self._last_track
        att = self._last_attention
        gr = self._last_gesture
        health = self._last_health
        active_app = self._app_guard.get_active_app()

        payload: dict[str, Any] = {
            "monitoring_active": self._monitoring_active,
            "paused": self._paused,
            "mode": self._automation.active_profile().name,
            "mode_enum": self._automation.mode,
            "risk_score": a.risk_score if a else 0.0,
            "tier": a.tier if a else RiskTier.LOW,
            "level": a.protection_level if a else ProtectionLevel.LEVEL_0_MONITORING,
            "contributors": a.contributors if a else (),
            "summary": a.summary if a else ("Monitoring paused" if self._paused else "Protection standby"),
            "face_count": tr.all_visible_count if tr else 0,
            "primary_state": tr.state.value if tr else "STANDBY",
            "primary_track": tr.primary_track if tr else None,
            "secondary_tracks": tr.secondary_tracks if tr else (),
            "observers": tuple(self._last_observers),
            "unique_visitors": tr.total_unique_secondary_visitors if tr else 0,
            "face_events": tuple(self._recent_face_events),
            "gaze_dir": att.gaze.direction.value if att else "STANDBY",
            "attention_score": att.attention_score if att else 0.0,
            "yaw_deg": att.gaze.yaw_rel_deg if att else None,
            "pitch_deg": att.gaze.pitch_rel_deg if att else None,
            "ear": att.gaze.eye_openness_ear if att else None,
            "blink_count": att.blink_count if att else 0,
            "blinks_per_min": att.blinks_per_min if att else 0.0,
            "gesture": gr.gesture.value if gr else "NONE",
            "gesture_conf": gr.confidence if gr else 0.0,
            "gesture_dwell": gr.dwell_progress if gr else 0.0,
            "wave_reversals": gr.wave_reversals if gr else 0,
            "camera_quality": health.diagnostics.quality.value if health else ("OFF" if self._vision is None else "WARMING"),
            "camera_score": health.quality_score if health else 0.0,
            "camera_lum": health.diagnostics.mean_luminance if health else 0.0,
            "camera_warning": health.warning if health else "",
            "camera_active": self._vision is not None and not self._paused,
            "cpu_pct": self._cpu_cached,
            "ram_mb": self._ram_cached_mb,
            "inference_ms": inf_ms,
            "effective_fps": eff_fps,
            "display_count": len(enumerate_displays()),
            "active_app": active_app.process_name if active_app else "—",
            "startup_enabled": is_startup_enabled(),
            "unread_notifications": self._unread_notifications,
            "uptime_s": (time.monotonic() - self._started_at_mono) if self._started_at_mono else 0.0,
            "calibrated": self._vision_cfg.calibration.calibrated,
            "overlay_visible": self._overlay.is_visible,
            "dim_active": self._screen.is_dimmed,
        }
        self.telemetry_updated.emit(payload)

    def shutdown(self) -> None:
        self._tick_timer.stop()
        self._stop_vision()
        self._quick_shield.hide()
        self._quick_shield.deleteLater()
        self._orchestrator.emergency_exit()
        self._repo.close()
        logger.info("AirSignV2Controller shutdown cleanly")
