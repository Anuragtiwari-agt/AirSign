"""Page 10 — Performance (real live rolling charts for CPU, RAM, Latency & FPS + worker health)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import ACCENT, SUCCESS, WARNING
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2, RollingLineChart


class PerformancePageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(PageHeaderV2("Performance", "Real-time CPU, RAM, inference latency, camera FPS & worker health measurements."))

        grid = QGridLayout()
        grid.setSpacing(14)
        self._cpu_chart = RollingLineChart("Process CPU Share", "%", ACCENT, min_max_y=15.0)
        self._ram_chart = RollingLineChart("Working Set RAM", "MB", SUCCESS, min_max_y=200.0)
        self._lat_chart = RollingLineChart("Inference Latency", "ms", WARNING, min_max_y=50.0)
        self._fps_chart = RollingLineChart("Camera / Effective FPS", "FPS", "#8B5CF6", min_max_y=20.0)
        grid.addWidget(self._cpu_chart, 0, 0)
        grid.addWidget(self._ram_chart, 0, 1)
        grid.addWidget(self._lat_chart, 1, 0)
        grid.addWidget(self._fps_chart, 1, 1)
        lay.addLayout(grid)

        health_card = CardV2(self, padding=14)
        ht = QLabel("Worker & Subsystem Health", health_card)
        ht.setObjectName("v2SectionTitle")
        health_card.body().addWidget(ht)
        self._table = QTableWidget(4, 3, health_card)
        self._table.setHorizontalHeaderLabels(["Component", "Status", "Detail"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        health_card.body().addWidget(self._table)
        lay.addWidget(health_card)

        self._ctrl.telemetry_updated.connect(self._on_telemetry)

    def _on_telemetry(self, d: dict) -> None:
        self._cpu_chart.push_value(d["cpu_pct"])
        self._ram_chart.push_value(d["ram_mb"])
        self._lat_chart.push_value(d["inference_ms"])
        self._fps_chart.push_value(d["effective_fps"])

        rows = [
            ("Camera Capture Worker", "ACTIVE" if d["camera_active"] else "IDLE", f"Quality: {d['camera_quality']}"),
            ("CPU Inference Pipeline", "ACTIVE" if d["camera_active"] else "STANDBY", f"{d['effective_fps']:.1f} FPS / {d['inference_ms']:.1f} ms"),
            ("Risk & Protection Engine", "ARMED" if d["monitoring_active"] else "STANDBY", f"Tier: {d['tier'].value} ({d['risk_score']:.0f})"),
            ("Multi-Monitor Overlay", "READY", f"{d['display_count']} connected display(s)"),
        ]
        for r, (c, st, det) in enumerate(rows):
            self._table.setItem(r, 0, QTableWidgetItem(c))
            self._table.setItem(r, 1, QTableWidgetItem(st))
            self._table.setItem(r, 2, QTableWidgetItem(det))
