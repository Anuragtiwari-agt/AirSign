"""AirSign Overview / Dashboard page — live metrics, shield toggle, risk arc, recent events."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController, LiveSnapshot
from airsign.core.enums import CameraState, GazeDirection, ProtectionState
from airsign.ui.theme import ACCENT, DANGER, SUCCESS, TEXT_PRIMARY, TEXT_SECONDARY, WARNING
from airsign.ui.widgets import GlassCard, MetricCard, RiskArcWidget, StatusPill, ToggleSwitch


def _fmt_duration(seconds: float) -> str:
    s = int(max(0.0, seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"


class OverviewPage(QWidget):
    """Commercial-grade dark glassmorphism Dashboard with live backend telemetry."""

    navigateRequested = Signal(str)

    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._ctrl.snapshotUpdated.connect(self.update_snapshot)
        self._ctrl.activityUpdated.connect(self.refresh_recent_activity)
        self.refresh_recent_activity()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("scrollBody")
        root = QVBoxLayout(body)
        root.setContentsMargins(26, 22, 26, 26)
        root.setSpacing(18)

        # Header
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Overview", body)
        title.setObjectName("pageTitle")
        sub = QLabel("Real-time offline webcam privacy protection status", body)
        sub.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        hdr.addLayout(title_col)
        hdr.addStretch()

        self._protect_btn = QPushButton("Protect Screen Now", body)
        self._protect_btn.setObjectName("secondaryBtn")
        self._protect_btn.setAccessibleName("Protect screen now")
        self._protect_btn.clicked.connect(self._ctrl.trigger_manual_protect)
        hdr.addWidget(self._protect_btn)

        self._lock_btn = QPushButton("Lock Windows", body)
        self._lock_btn.setObjectName("dangerBtn")
        self._lock_btn.setAccessibleName("Lock Windows workstation now")
        self._lock_btn.clicked.connect(self._ctrl.lock_now)
        hdr.addWidget(self._lock_btn)
        root.addLayout(hdr)

        # Top Hero Row (Shield Switch Card + Risk Arc Card)
        hero_row = QHBoxLayout()
        hero_row.setSpacing(16)

        self._hero_card = GlassCard(body, object_name="glassCardSafe", padding=22)
        hero_top = QHBoxLayout()
        hero_info = QVBoxLayout()
        hero_info.setSpacing(6)

        self._state_pill = StatusPill("INITIALIZING", TEXT_SECONDARY, self._hero_card)
        hero_info.addWidget(self._state_pill, alignment=Qt.AlignmentFlag.AlignLeft)

        self._hero_title = QLabel("Starting Protection Engine...", self._hero_card)
        self._hero_title.setStyleSheet("font-size: 24px; font-weight: 700; color: #F2F6FC;")
        hero_info.addWidget(self._hero_title)

        self._hero_desc = QLabel("Waiting for initial webcam & privacy engine readings.", self._hero_card)
        self._hero_desc.setObjectName("muted")
        self._hero_desc.setWordWrap(True)
        hero_info.addWidget(self._hero_desc)

        hero_top.addLayout(hero_info, stretch=1)

        toggle_col = QVBoxLayout()
        toggle_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toggle_col.setSpacing(6)
        self._master_toggle = ToggleSwitch(self._ctrl.protection_enabled, large=True, parent=self._hero_card)
        self._master_toggle.setAccessibleName("Master protection toggle")
        self._master_toggle.toggled.connect(self._ctrl.set_protection_enabled)
        self._toggle_lbl = QLabel("SHIELD", self._hero_card)
        self._toggle_lbl.setObjectName("metricLabel")
        self._toggle_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toggle_col.addWidget(self._master_toggle, alignment=Qt.AlignmentFlag.AlignCenter)
        toggle_col.addWidget(self._toggle_lbl)
        hero_top.addLayout(toggle_col)

        self._hero_card.body().addLayout(hero_top)

        # Quick action strip inside hero
        quick_row = QHBoxLayout()
        self._cal_cta = QPushButton("Calibrate Primary User", self._hero_card)
        self._cal_cta.setObjectName("primaryBtn")
        self._cal_cta.clicked.connect(lambda: self.navigateRequested.emit("live"))
        self._pause_btn = QPushButton("Pause Monitoring", self._hero_card)
        self._pause_btn.setObjectName("secondaryBtn")
        self._pause_btn.clicked.connect(self._ctrl.toggle_pause)
        quick_row.addWidget(self._cal_cta)
        quick_row.addWidget(self._pause_btn)
        quick_row.addStretch()
        self._hero_card.body().addLayout(quick_row)

        hero_row.addWidget(self._hero_card, stretch=3)

        # Risk Arc Card
        risk_card = GlassCard(body, padding=16)
        risk_title = QLabel("THREAT SCORE", risk_card)
        risk_title.setObjectName("metricLabel")
        risk_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._risk_arc = RiskArcWidget(risk_card)
        self._risk_sub = QLabel("All signals local & offline", risk_card)
        self._risk_sub.setObjectName("muted")
        self._risk_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        risk_card.body().setAlignment(Qt.AlignmentFlag.AlignCenter)
        risk_card.body().addWidget(risk_title)
        risk_card.body().addWidget(self._risk_arc, alignment=Qt.AlignmentFlag.AlignCenter)
        risk_card.body().addWidget(self._risk_sub)
        hero_row.addWidget(risk_card, stretch=1)
        root.addLayout(hero_row)

        # 6 Live KPI Cards (clean 3x2 grid — zero crowding!)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)

        self._kpi_faces = MetricCard("Detected Faces", "0", "No faces in view", body)
        self._kpi_primary = MetricCard("Primary User", "—", "Calibration status", body)
        self._kpi_gaze = MetricCard("Gaze Direction", "—", "Head pose estimate", body)
        self._kpi_camera = MetricCard("Camera Status", "—", "Connecting...", body)
        self._kpi_cpu = MetricCard("CPU Usage", "0.0%", "Local CPU inference", body)
        self._kpi_duration = MetricCard("Monitoring Duration", "00:00:00", "Current session", body)

        grid.addWidget(self._kpi_faces, 0, 0)
        grid.addWidget(self._kpi_primary, 0, 1)
        grid.addWidget(self._kpi_gaze, 0, 2)
        grid.addWidget(self._kpi_camera, 1, 0)
        grid.addWidget(self._kpi_cpu, 1, 1)
        grid.addWidget(self._kpi_duration, 1, 2)
        root.addLayout(grid)

        # Recent Activity Card
        act_card = GlassCard(body, padding=18)
        act_hdr = QHBoxLayout()
        act_title = QLabel("Recent Security Activity", act_card)
        act_title.setObjectName("sectionTitle")
        view_all = QPushButton("View All →", act_card)
        view_all.setObjectName("secondaryBtn")
        view_all.clicked.connect(lambda: self.navigateRequested.emit("activity"))
        act_hdr.addWidget(act_title)
        act_hdr.addStretch()
        act_hdr.addWidget(view_all)
        act_card.body().addLayout(act_hdr)

        self._recent_layout = QVBoxLayout()
        self._recent_layout.setSpacing(6)
        act_card.body().addLayout(self._recent_layout)
        root.addWidget(act_card)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)

    def update_snapshot(self, s: LiveSnapshot) -> None:
        # Sync master toggle without re-emitting
        self._master_toggle.setChecked(s.protection_enabled, emit_signal=False)
        self._toggle_lbl.setText("ON" if s.protection_enabled else "OFF")
        self._pause_btn.setText("Resume Monitoring" if s.state == ProtectionState.PAUSED else "Pause Monitoring")
        self._cal_cta.setText("Recalibrate User" if s.calibrated else "Calibrate Primary User")

        # Hero visual state
        if s.state == ProtectionState.PROTECTION_ACTIVE:
            self._hero_card.set_variant("glassCardDanger")
            self._state_pill.set_state("PROTECTED", DANGER)
            self._hero_title.setText("Screen Protected")
            self._hero_desc.setText(f"Active trigger: {s.reason.value.replace('_', ' ').title()}" + (" (manual latch)" if s.manual_latch else ""))
        elif s.state == ProtectionState.SUSPICIOUS:
            self._hero_card.set_variant("glassCardWarn")
            self._state_pill.set_state("SUSPICIOUS", WARNING)
            self._hero_title.setText("Elevated Privacy Risk")
            self._hero_desc.setText(f"Monitoring threat closely: {s.reason.value.replace('_', ' ').title()}")
        elif s.state == ProtectionState.ERROR:
            self._hero_card.set_variant("glassCardDanger")
            self._state_pill.set_state("ERROR", DANGER)
            self._hero_title.setText("Camera / Engine Error")
            self._hero_desc.setText("Check webcam connection. Manual hotkeys remain active.")
        elif s.state == ProtectionState.PAUSED:
            self._hero_card.set_variant("glassCard")
            self._state_pill.set_state("PAUSED", WARNING)
            self._hero_title.setText("Monitoring Paused")
            self._hero_desc.setText("Automatic detection is suspended. Click Resume anytime.")
        elif s.state == ProtectionState.IDLE:
            self._hero_card.set_variant("glassCard")
            self._state_pill.set_state("UNPROTECTED", TEXT_SECONDARY)
            self._hero_title.setText("Protection Turned Off")
            self._hero_desc.setText("Toggle Shield ON to resume anti-shoulder-surfing monitoring.")
        else:
            self._hero_card.set_variant("glassCardSafe")
            self._state_pill.set_state("MONITORING", SUCCESS)
            self._hero_title.setText("You Are Protected")
            desc = (
                "Primary user verified & watching screen."
                if s.calibrated
                else "Away & multi-face shields active — calibrate once in Live Monitor for primary-user lock."
            )
            self._hero_desc.setText(desc)

        self._risk_arc.set_score(s.risk_score)
        self._risk_sub.setText(f"Policy: {s.app_policy.value}" + (f" ({s.active_app})" if s.active_app else ""))

        # Live KPI updates (100% real backend values)
        face_col = DANGER if s.extra_face_confirmed else (SUCCESS if s.detected_faces == 1 else TEXT_PRIMARY)
        face_sub = "Additional viewer alert!" if s.extra_face_confirmed else (
            "Solo viewer" if s.detected_faces == 1 else ("No face in view" if s.detected_faces == 0 else "Multiple faces detected")
        )
        self._kpi_faces.set_metric(str(s.detected_faces), face_sub, face_col)

        prim_col = SUCCESS if s.primary_present else (WARNING if not s.calibrated else DANGER)
        prim_txt = "Tracked" if s.primary_present else ("Uncalibrated" if not s.calibrated else s.primary_track_state.title())
        prim_sub = f"Confidence {s.face_confidence:.0%}" if s.face_confidence > 0 else ("Run calibration" if not s.calibrated else "Temporary grace / lost")
        self._kpi_primary.set_metric(prim_txt, prim_sub, prim_col)

        gaze_col = SUCCESS if s.gaze_direction == GazeDirection.LOOKING_AT_SCREEN else (
            WARNING if s.gaze_direction == GazeDirection.UNCERTAIN else DANGER
        )
        gaze_label = s.gaze_direction.value.replace("_", " ").title()
        gaze_sub = f"Yaw {s.yaw_rel_deg:+.0f}° · Pitch {s.pitch_rel_deg:+.0f}°" if s.yaw_rel_deg is not None and s.pitch_rel_deg is not None else "Coarse head-pose state"
        self._kpi_gaze.set_metric(gaze_label, gaze_sub, gaze_col)

        cam_col = SUCCESS if s.camera_state == CameraState.ACTIVE else (WARNING if s.camera_state in (CameraState.CONNECTING, CameraState.RECONNECTING) else DANGER)
        self._kpi_camera.set_metric(
            s.camera_state.value.title(),
            f"{s.camera_fps:.1f} FPS · Lum {s.camera_luminance:.0f}" if s.camera_state == CameraState.ACTIVE else s.camera_name,
            cam_col,
        )

        cpu_col = SUCCESS if s.cpu_pct < 15.0 else (WARNING if s.cpu_pct < 30.0 else DANGER)
        self._kpi_cpu.set_metric(f"{s.cpu_pct:.1f}%", "Process CPU (normalized)", cpu_col)

        self._kpi_duration.set_metric(_fmt_duration(s.monitoring_seconds), "Active monitoring time", ACCENT if s.protection_enabled else TEXT_SECONDARY)

    def refresh_recent_activity(self) -> None:
        while self._recent_layout.count():
            item = self._recent_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        events = self._ctrl.repo.query(limit=5)
        if not events:
            empty = QLabel("No security events recorded yet. Events appear here as AirSign runs.")
            empty.setObjectName("muted")
            self._recent_layout.addWidget(empty)
            return

        color_map = {"CRITICAL": DANGER, "HIGH": DANGER, "MEDIUM": WARNING, "LOW": ACCENT, "INFO": SUCCESS}
        for ev in events:
            wrap = QWidget()
            wrap.setStyleSheet("background: transparent;")
            row = QHBoxLayout(wrap)
            row.setContentsMargins(2, 3, 2, 3)
            row.setSpacing(10)
            dot = QLabel("●", wrap)
            dot.setFixedWidth(12)
            dot.setStyleSheet(f"color: {color_map.get(ev.threat_level, TEXT_SECONDARY)}; font-size: 10px;")
            ts = datetime.fromtimestamp(ev.ts_utc_ms / 1000.0).strftime("%H:%M:%S")
            ts_lbl = QLabel(ts, wrap)
            ts_lbl.setFixedWidth(64)
            ts_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
            desc_lbl = QLabel(ev.description, wrap)
            desc_lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px;")
            badge = QLabel(ev.action, wrap)
            badge.setStyleSheet(
                f"color: {TEXT_SECONDARY}; background-color: rgba(147,164,186,28); border-radius: 6px; padding: 3px 9px; font-size: 10px; font-weight: 600;"
            )
            row.addWidget(dot)
            row.addWidget(ts_lbl)
            row.addWidget(desc_lbl, stretch=1)
            row.addWidget(badge)
            self._recent_layout.addWidget(wrap)
