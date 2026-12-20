"""Detection Settings page — all sliders & combos directly wired to live VisionEngine & PrivacyEngine."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController
from airsign.core.config import SchedulerConfig
from airsign.core.enums import PowerProfile
from airsign.ui.widgets import GlassCard

_RESOLUTIONS = [("480 × 360 (Eco)", 480, 360), ("640 × 480 (Balanced)", 640, 480), ("1280 × 720 (HD)", 1280, 720)]


class DetectionPage(QWidget):
    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_values()
        self._ctrl.configChanged.connect(lambda _c: self._load_values())

    def _slider_row(self, parent: GlassCard, label: str, lo: int, hi: int, unit_fn) -> tuple[QSlider, QLabel]:
        row = QHBoxLayout()
        lbl = QLabel(label, parent)
        lbl.setMinimumWidth(230)
        slider = QSlider(Qt.Orientation.Horizontal, parent)
        slider.setRange(lo, hi)
        slider.setAccessibleName(label)
        val_lbl = QLabel("", parent)
        val_lbl.setMinimumWidth(84)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setStyleSheet("color: #55C8FF; font-weight: 600;")
        slider.valueChanged.connect(lambda v: val_lbl.setText(unit_fn(v)))
        row.addWidget(lbl)
        row.addWidget(slider, stretch=1)
        row.addWidget(val_lbl)
        parent.body().addLayout(row)
        return slider, val_lbl

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("scrollBody")
        root = QVBoxLayout(body)
        root.setContentsMargins(26, 22, 26, 26)
        root.setSpacing(16)

        t = QLabel("Detection Settings", body)
        t.setObjectName("pageTitle")
        s = QLabel("Tune computer vision sensitivity, timing, and CPU budget", body)
        s.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(s)

        # Face & Gaze sensitivity card
        fg_card = GlassCard(body)
        fg_title = QLabel("Face & Gaze Sensitivity", fg_card)
        fg_title.setObjectName("sectionTitle")
        fg_card.body().addWidget(fg_title)

        self._face_conf, self._face_conf_lbl = self._slider_row(fg_card, "Face Detection Confidence", 40, 90, lambda v: f"{v}%")
        self._extra_delay, self._extra_delay_lbl = self._slider_row(fg_card, "Additional-Face Delay", 0, 30, lambda v: f"{v / 10:.1f}s")
        self._gaze_angle, self._gaze_angle_lbl = self._slider_row(fg_card, "Gaze Sensitivity (Yaw Angle)", 14, 45, lambda v: f"±{v}°")
        self._away_timeout, self._away_timeout_lbl = self._slider_row(fg_card, "Looking-Away Timeout", 5, 120, lambda v: f"{v / 10:.1f}s")
        root.addWidget(fg_card)

        # Performance & Camera card
        cam_card = GlassCard(body)
        cam_title = QLabel("Camera & Processing Performance", cam_card)
        cam_title.setObjectName("sectionTitle")
        cam_card.body().addWidget(cam_title)

        self._fps_slider, self._fps_lbl = self._slider_row(cam_card, "Detection Target FPS", 5, 30, lambda v: f"{v} FPS")

        res_row = QHBoxLayout()
        res_lbl = QLabel("Camera Resolution", cam_card)
        res_lbl.setMinimumWidth(230)
        self._res_combo = QComboBox(cam_card)
        for label, w, h in _RESOLUTIONS:
            self._res_combo.addItem(label, (w, h))
        res_row.addWidget(res_lbl)
        res_row.addWidget(self._res_combo, stretch=1)
        cam_card.body().addLayout(res_row)

        prof_row = QHBoxLayout()
        prof_lbl = QLabel("CPU Power Profile", cam_card)
        prof_lbl.setMinimumWidth(230)
        self._prof_combo = QComboBox(cam_card)
        self._prof_combo.addItem("Eco (Lowest CPU)", PowerProfile.ECO)
        self._prof_combo.addItem("Balanced (Recommended)", PowerProfile.BALANCED)
        self._prof_combo.addItem("Performance (Fastest Response)", PowerProfile.PERFORMANCE)
        prof_row.addWidget(prof_lbl)
        prof_row.addWidget(self._prof_combo, stretch=1)
        cam_card.body().addLayout(prof_row)
        root.addWidget(cam_card)

        # Calibration Management card
        cal_card = GlassCard(body)
        cal_title = QLabel("Calibration Management", cal_card)
        cal_title.setObjectName("sectionTitle")
        cal_card.body().addWidget(cal_title)

        self._cal_info = QLabel("", cal_card)
        self._cal_info.setObjectName("muted")
        self._cal_info.setWordWrap(True)
        cal_card.body().addWidget(self._cal_info)

        cal_btns = QHBoxLayout()
        btn_cal = QPushButton("Start Recalibration", cal_card)
        btn_cal.setObjectName("primaryBtn")
        btn_cal.clicked.connect(self._ctrl.start_calibration)
        btn_reset = QPushButton("Reset Calibration", cal_card)
        btn_reset.setObjectName("secondaryBtn")
        btn_reset.clicked.connect(self._ctrl.reset_calibration)
        cal_btns.addWidget(btn_cal)
        cal_btns.addWidget(btn_reset)
        cal_btns.addStretch()
        cal_card.body().addLayout(cal_btns)
        root.addWidget(cal_card)

        # Save row
        save_row = QHBoxLayout()
        self._status_lbl = QLabel("", body)
        self._status_lbl.setObjectName("muted")
        save_btn = QPushButton("Apply & Save Detection Settings", body)
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._save)
        save_row.addWidget(self._status_lbl)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        root.addLayout(save_row)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)

    def _load_values(self) -> None:
        cfg = self._ctrl.config
        self._face_conf.setValue(int(round(cfg.vision.face.min_detection_confidence * 100)))
        self._face_conf_lbl.setText(f"{self._face_conf.value()}%")
        self._extra_delay.setValue(int(round(cfg.privacy.extra_face_persist_s * 10)))
        self._extra_delay_lbl.setText(f"{self._extra_delay.value() / 10:.1f}s")
        self._gaze_angle.setValue(int(round(abs(cfg.vision.gaze.yaw_right_deg))))
        self._gaze_angle_lbl.setText(f"±{self._gaze_angle.value()}°")
        self._away_timeout.setValue(int(round(cfg.vision.gaze.away_timeout_s * 10)))
        self._away_timeout_lbl.setText(f"{self._away_timeout.value() / 10:.1f}s")
        self._fps_slider.setValue(cfg.vision.camera.target_fps)
        self._fps_lbl.setText(f"{cfg.vision.camera.target_fps} FPS")

        cur_res = (cfg.vision.camera.width, cfg.vision.camera.height)
        for i in range(self._res_combo.count()):
            if self._res_combo.itemData(i) == cur_res:
                self._res_combo.setCurrentIndex(i)
                break
        for i in range(self._prof_combo.count()):
            if self._prof_combo.itemData(i) == cfg.vision.scheduler.power_profile:
                self._prof_combo.setCurrentIndex(i)
                break

        cal = cfg.vision.calibration
        if cal.calibrated:
            self._cal_info.setText(
                f"Calibrated · Anchor=({cal.primary_cx:.2f}, {cal.primary_cy:.2f}) · "
                f"Baseline Yaw={cal.base_yaw_deg:+.1f}°, Pitch={cal.base_pitch_deg:+.1f}° · "
                f"Lighting={cal.lighting_condition.value} · {cal.camera_alignment_hint}"
            )
        else:
            self._cal_info.setText("Primary user is not calibrated yet. Open Live Monitor or click Start Recalibration.")

    def _save(self) -> None:
        cfg = self._ctrl.config
        w, h = self._res_combo.currentData()
        profile: PowerProfile = self._prof_combo.currentData()
        yaw = float(self._gaze_angle.value())
        new_vision = replace(
            cfg.vision,
            camera=replace(cfg.vision.camera, width=w, height=h, target_fps=self._fps_slider.value()),
            face=replace(cfg.vision.face, min_detection_confidence=self._face_conf.value() / 100.0),
            gaze=replace(cfg.vision.gaze, yaw_left_deg=-yaw, yaw_right_deg=yaw, away_timeout_s=self._away_timeout.value() / 10.0),
            scheduler=SchedulerConfig.for_profile(profile),
        )
        new_privacy = replace(
            cfg.privacy,
            extra_face_persist_s=self._extra_delay.value() / 10.0,
            looking_away_persist_s=max(0.4, self._away_timeout.value() / 10.0 * 0.5),
        )
        self._ctrl.apply_config(replace(cfg, vision=new_vision, privacy=new_privacy))
        self._status_lbl.setText("Settings saved & applied live.")
