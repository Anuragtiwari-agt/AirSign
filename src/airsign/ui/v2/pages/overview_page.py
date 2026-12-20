"""Page 1 — Overview Dashboard (zero hardcoded mock telemetry)."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import AutomationMode
from airsign.ui.v2.theme_v2 import ACCENT, DANGER, SUCCESS, TEXT_PRIMARY, TEXT_SECONDARY, WARNING
from airsign.ui.v2.widgets_v2 import CardV2, KpiTileV2, PageHeaderV2, RiskGaugeWidget, tier_color
from airsign.ui.widgets import ToggleSwitch


class OverviewPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        body_w = QWidget()
        body_w.setObjectName("v2PageScrollHost")
        lay = QVBoxLayout(body_w)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)
        scroll.setWidget(body_w)

        hdr = PageHeaderV2("Overview", "Real-time privacy posture, local CPU telemetry, and instant shield controls.")
        self._quick_btn = QPushButton("Quick Shield", self)
        self._quick_btn.setObjectName("v2SecondaryBtn")
        self._quick_btn.clicked.connect(lambda: self._ctrl.toggle_quick_shield())
        self._shield_btn = QPushButton("Shield Now", self)
        self._shield_btn.setObjectName("v2PrimaryBtn")
        self._shield_btn.clicked.connect(self._ctrl.trigger_manual_shield)
        hdr.actions().addWidget(self._quick_btn)
        hdr.actions().addWidget(self._shield_btn)
        lay.addWidget(hdr)

        # Hero row: Protection toggle + Risk Gauge
        hero_row = QHBoxLayout()
        hero_row.setSpacing(16)

        self._hero_card = CardV2(self, variant="v2Card", padding=20)
        top = QHBoxLayout()
        info_col = QVBoxLayout()
        self._status_title = QLabel("Protection Standby", self._hero_card)
        self._status_title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {TEXT_PRIMARY};")
        self._status_sub = QLabel("Enable protection to start local CPU webcam monitoring.", self._hero_card)
        self._status_sub.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 13px;")
        self._status_sub.setWordWrap(True)
        info_col.addWidget(self._status_title)
        info_col.addWidget(self._status_sub)
        top.addLayout(info_col, stretch=1)
        self._main_toggle = ToggleSwitch(checked=False, large=True, parent=self._hero_card)
        self._main_toggle.setAccessibleName("Toggle AirSign Protection")
        self._main_toggle.toggled.connect(self._ctrl.set_monitoring)
        top.addWidget(self._main_toggle, alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._hero_card.body().addLayout(top)

        # Quick mode pills
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        mode_lbl = QLabel("Mode:", self._hero_card)
        mode_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        mode_row.addWidget(mode_lbl)
        for m, label in (
            (AutomationMode.WORK, "Work"),
            (AutomationMode.STRICT, "Strict"),
            (AutomationMode.MEETING, "Meeting"),
            (AutomationMode.PRESENTATION, "Present"),
        ):
            b = QPushButton(label, self._hero_card)
            b.setObjectName("v2SecondaryBtn")
            b.clicked.connect(lambda _=False, mode=m: self._ctrl.set_mode(mode))
            mode_row.addWidget(b)
        mode_row.addStretch()
        self._hero_card.body().addLayout(mode_row)
        hero_row.addWidget(self._hero_card, stretch=2)

        gauge_card = CardV2(self, padding=14)
        self._gauge = RiskGaugeWidget(gauge_card)
        gauge_card.body().addWidget(self._gauge)
        hero_row.addWidget(gauge_card, stretch=1)
        lay.addLayout(hero_row)

        # KPI grid (9 real live metrics)
        grid = QGridLayout()
        grid.setSpacing(12)
        self._k_faces = KpiTileV2("Detected Faces", "0", "Waiting for camera")
        self._k_primary = KpiTileV2("Primary User", "STANDBY", "Calibration required for anchor")
        self._k_gaze = KpiTileV2("Gaze Status", "STANDBY", "Coarse head/iris estimate")
        self._k_profile = KpiTileV2("Active Profile", "Work Mode", "Balanced policy")
        self._k_camera = KpiTileV2("Camera Health", "OFF", "Local UVC feed")
        self._k_cpu = KpiTileV2("CPU Usage", "0.0%", "Process share")
        self._k_ram = KpiTileV2("RAM Usage", "0 MB", "Working set")
        self._k_fps = KpiTileV2("Inference FPS", "0.0", "CPU-only pipeline")
        self._k_displays = KpiTileV2("Displays", "1", "Multi-monitor ready")
        tiles = [
            self._k_faces, self._k_primary, self._k_gaze,
            self._k_profile, self._k_camera, self._k_cpu,
            self._k_ram, self._k_fps, self._k_displays,
        ]
        for idx, tile in enumerate(tiles):
            grid.addWidget(tile, idx // 3, idx % 3)
        lay.addLayout(grid)

        # Recent Activity table
        act_card = CardV2(self, padding=16)
        ah = QLabel("Recent Activity", act_card)
        ah.setObjectName("v2SectionTitle")
        act_card.body().addWidget(ah)
        self._act_table = QTableWidget(0, 4, act_card)
        self._act_table.setHorizontalHeaderLabels(["Time", "Category", "Level", "Description"])
        self._act_table.horizontalHeader().setStretchLastSection(True)
        self._act_table.verticalHeader().setVisible(False)
        self._act_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._act_table.setAlternatingRowColors(True)
        self._act_table.setMinimumHeight(180)
        act_card.body().addWidget(self._act_table)
        lay.addWidget(act_card)

        self._ctrl.telemetry_updated.connect(self._on_telemetry)
        self._ctrl.activity_changed.connect(self._refresh_recent)
        self._refresh_recent()

    def _on_telemetry(self, d: dict) -> None:
        active = bool(d["monitoring_active"])
        paused = bool(d["paused"])
        self._main_toggle.setChecked(active and not paused, emit_signal=False)

        tier = d["tier"]
        score = float(d["risk_score"])
        tcol = tier_color(tier)
        if not active:
            self._hero_card.set_variant("v2Card")
            self._status_title.setText("Protection Standby")
            self._status_sub.setText("Turn the switch ON to start local webcam privacy monitoring.")
        elif paused:
            self._hero_card.set_variant("v2CardWarn")
            self._status_title.setText("Monitoring Paused")
            self._status_sub.setText("Camera capture paused. Manual Shield and Lock remain ready.")
        elif d["overlay_visible"]:
            self._hero_card.set_variant("v2CardDanger")
            self._status_title.setText(f"{d['level'].value.replace('_', ' ')} Active")
            self._status_sub.setText(d["summary"])
        else:
            self._hero_card.set_variant("v2CardSafe" if score < 25 else "v2CardWarn")
            self._status_title.setText("Shield Armed & Monitoring" if score < 25 else f"Elevated Risk ({tier.value})")
            self._status_sub.setText(d["summary"])

        self._gauge.set_risk(score, tier, d["level"].value.replace("_", " "))
        fc = int(d["face_count"])
        self._k_faces.set_value(str(fc), f"Unique visitors: {d['unique_visitors']}", DANGER if fc >= 2 else SUCCESS if fc == 1 else TEXT_PRIMARY)
        self._k_primary.set_value(str(d["primary_state"]), "Calibrated" if d["calibrated"] else "Not calibrated", SUCCESS if d["primary_state"] == "TRACKED" else WARNING if d["primary_state"] == "LOST" else TEXT_PRIMARY)
        self._k_gaze.set_value(str(d["gaze_dir"]).replace("_", " "), f"Attention: {d['attention_score']:.2f}", ACCENT if d["gaze_dir"] == "LOOKING_AT_SCREEN" else TEXT_PRIMARY)
        self._k_profile.set_value(str(d["mode"]), f"Active app: {d['active_app']}", ACCENT)
        cq = str(d["camera_quality"])
        self._k_camera.set_value(cq, d["camera_warning"] or f"Lum: {d['camera_lum']:.0f}", SUCCESS if cq == "OK" else WARNING if cq in ("WARMING", "LOW_CONTRAST") else TEXT_SECONDARY)
        self._k_cpu.set_value(f"{d['cpu_pct']:.1f}%", "Process share", TEXT_PRIMARY)
        self._k_ram.set_value(f"{d['ram_mb']:.0f} MB", "Local memory", TEXT_PRIMARY)
        self._k_fps.set_value(f"{d['effective_fps']:.1f}", f"Latency: {d['inference_ms']:.1f} ms", ACCENT)
        self._k_displays.set_value(str(d["display_count"]), "Multi-monitor overlay ready", tcol if active else TEXT_PRIMARY)

    def _refresh_recent(self) -> None:
        events = self._ctrl.query_activity(limit=8)
        self._act_table.setRowCount(len(events))
        for r, ev in enumerate(events):
            ts = datetime.fromtimestamp(ev.ts_utc_ms / 1000.0).strftime("%H:%M:%S")
            self._act_table.setItem(r, 0, QTableWidgetItem(ts))
            self._act_table.setItem(r, 1, QTableWidgetItem(ev.category))
            self._act_table.setItem(r, 2, QTableWidgetItem(ev.threat_level))
            self._act_table.setItem(r, 3, QTableWidgetItem(ev.description))
