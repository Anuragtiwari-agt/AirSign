"""Page 4 — Detection Engine configuration & Calibration Management."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import ACCENT, TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class DetectionEnginePageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        w = QWidget()
        w.setObjectName("v2PageScrollHost")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)
        scroll.setWidget(w)

        lay.addWidget(PageHeaderV2("Detection Engine", "Tune local CPU face, gaze, blink filtering, persistence & calibration baselines."))

        card = CardV2(self, padding=18)
        form = QFormLayout()
        form.setSpacing(12)

        cfg = self._ctrl.vision_config
        self._face_conf = QSlider(Qt.Orientation.Horizontal, card)
        self._face_conf.setRange(35, 95)
        self._face_conf.setValue(int(cfg.face.min_detection_confidence * 100))
        form.addRow("Face Detection Sensitivity (%)", self._face_conf)

        self._yaw_thr = QDoubleSpinBox(card)
        self._yaw_thr.setRange(12.0, 50.0)
        self._yaw_thr.setValue(abs(cfg.gaze.yaw_left_deg))
        form.addRow("Head Yaw Away Threshold (°)", self._yaw_thr)

        self._pitch_thr = QDoubleSpinBox(card)
        self._pitch_thr.setRange(10.0, 40.0)
        self._pitch_thr.setValue(abs(cfg.gaze.pitch_down_deg))
        form.addRow("Head Pitch Threshold (°)", self._pitch_thr)

        self._blink_grace = QDoubleSpinBox(card)
        self._blink_grace.setRange(0.15, 1.50)
        self._blink_grace.setSingleStep(0.05)
        self._blink_grace.setValue(cfg.gaze.ear_blink_grace_s)
        form.addRow("Blink Filtering Grace (s)", self._blink_grace)

        self._extra_confirm = QSpinBox(card)
        self._extra_confirm.setRange(1, 10)
        self._extra_confirm.setValue(cfg.face.extra_face_confirm_frames)
        form.addRow("Additional-Face Persistence (frames)", self._extra_confirm)

        self._fps = QSpinBox(card)
        self._fps.setRange(5, 30)
        self._fps.setValue(cfg.camera.target_fps)
        form.addRow("Detection Target FPS", self._fps)

        self._res = QComboBox(card)
        self._res.addItem("480×360 (Eco CPU)", (480, 360))
        self._res.addItem("640×480 (Balanced)", (640, 480))
        self._res.addItem("1280×720 (High)", (1280, 720))
        self._res.setCurrentIndex(1)
        form.addRow("Camera Resolution", self._res)

        card.body().addLayout(form)
        apply_btn = QPushButton("Apply Detection Settings", card)
        apply_btn.setObjectName("v2PrimaryBtn")
        apply_btn.clicked.connect(self._apply)
        card.body().addWidget(apply_btn, alignment=Qt.AlignmentFlag.AlignRight)
        lay.addWidget(card)

        # Calibration & Lighting Card
        cal_card = CardV2(self, padding=18)
        ct = QLabel("Lighting & Primary User Calibration", cal_card)
        ct.setObjectName("v2SectionTitle")
        cal_card.body().addWidget(ct)
        self._light_lbl = QLabel("Lighting Quality: waiting for active camera...", cal_card)
        self._light_lbl.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self._cal_lbl = QLabel("Status: Calibrated" if cfg.calibration.calibrated else "Status: Not calibrated", cal_card)
        self._cal_lbl.setStyleSheet(f"color: {ACCENT}; font-weight: 600;")
        cal_card.body().addWidget(self._light_lbl)
        cal_card.body().addWidget(self._cal_lbl)

        btn_row = QHBoxLayout()
        start_cal = QPushButton("Start / Recalibrate", cal_card)
        start_cal.setObjectName("v2PrimaryBtn")
        start_cal.clicked.connect(self._ctrl.start_calibration)
        rst_cal = QPushButton("Reset Calibration", cal_card)
        rst_cal.setObjectName("v2SecondaryBtn")
        rst_cal.clicked.connect(self._ctrl.reset_calibration)
        btn_row.addWidget(start_cal)
        btn_row.addWidget(rst_cal)
        btn_row.addStretch()
        cal_card.body().addLayout(btn_row)
        lay.addWidget(cal_card)
        lay.addStretch()

        self._ctrl.telemetry_updated.connect(
            lambda d: self._light_lbl.setText(f"Lighting Quality: {d['camera_quality']} (score {d['camera_score']:.2f}, lum {d['camera_lum']:.0f})")
        )
        self._ctrl.calibration_updated.connect(
            lambda p: self._cal_lbl.setText(f"Status: {p.status.value} ({int(p.progress*100)}%) — {p.message}")
        )

    def _apply(self) -> None:
        cfg = self._ctrl.vision_config
        w, h = self._res.currentData()
        new_cfg = replace(
            cfg,
            camera=replace(cfg.camera, width=w, height=h, target_fps=self._fps.value()),
            face=replace(
                cfg.face,
                min_detection_confidence=self._face_conf.value() / 100.0,
                extra_face_confirm_frames=self._extra_confirm.value(),
            ),
            gaze=replace(
                cfg.gaze,
                yaw_left_deg=-self._yaw_thr.value(),
                yaw_right_deg=self._yaw_thr.value(),
                pitch_down_deg=-self._pitch_thr.value(),
                pitch_up_deg=self._pitch_thr.value(),
                ear_blink_grace_s=self._blink_grace.value(),
            ),
        )
        self._ctrl.update_vision_config(new_cfg)
