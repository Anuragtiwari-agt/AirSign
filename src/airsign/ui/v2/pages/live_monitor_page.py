"""Page 2 — Live Monitor with overlays, camera selector, calibration & privacy preview toggle."""

from __future__ import annotations

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import ACCENT, TEXT_MUTED, TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class LiveMonitorPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        self._show_preview = True

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        hdr = PageHeaderV2("Live Monitor", "Local preview with bounding boxes, coarse gaze, head pose & calibration (never saved).")
        self._hide_chk = QCheckBox("Show Preview", self)
        self._hide_chk.setChecked(True)
        self._hide_chk.toggled.connect(self._on_toggle_preview)
        self._cam_combo = QComboBox(self)
        self._cam_combo.setMinimumWidth(180)
        self._cam_combo.currentIndexChanged.connect(self._on_camera_selected)
        rescan_btn = QPushButton("Rescan", self)
        rescan_btn.setObjectName("v2SecondaryBtn")
        rescan_btn.clicked.connect(self._ctrl.refresh_cameras)
        cal_btn = QPushButton("Calibrate", self)
        cal_btn.setObjectName("v2PrimaryBtn")
        cal_btn.clicked.connect(self._ctrl.start_calibration)
        hdr.actions().addWidget(self._hide_chk)
        hdr.actions().addWidget(self._cam_combo)
        hdr.actions().addWidget(rescan_btn)
        hdr.actions().addWidget(cal_btn)
        lay.addWidget(hdr)

        main_row = QHBoxLayout()
        main_row.setSpacing(14)

        cam_card = CardV2(self, padding=10)
        self._video_lbl = QLabel("Enable protection on Overview to view live local camera feed.", cam_card)
        self._video_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video_lbl.setMinimumSize(520, 360)
        self._video_lbl.setStyleSheet(f"background: #070D19; border-radius: 10px; color: {TEXT_MUTED};")
        cam_card.body().addWidget(self._video_lbl, stretch=1)
        main_row.addWidget(cam_card, stretch=3)

        side_card = CardV2(self, padding=16)
        side_title = QLabel("Live Detection Telemetry", side_card)
        side_title.setObjectName("v2SectionTitle")
        side_card.body().addWidget(side_title)
        self._lbl_faces = QLabel("Faces: 0", side_card)
        self._lbl_primary = QLabel("Primary: STANDBY", side_card)
        self._lbl_gaze = QLabel("Gaze: STANDBY", side_card)
        self._lbl_pose = QLabel("Head Pose: —", side_card)
        self._lbl_conf = QLabel("Attention Score: —", side_card)
        self._lbl_ear = QLabel("EAR / Blinks: —", side_card)
        self._lbl_light = QLabel("Lighting: OFF", side_card)
        self._lbl_cal = QLabel("Calibration: Pending", side_card)
        for lbl in (self._lbl_faces, self._lbl_primary, self._lbl_gaze, self._lbl_pose, self._lbl_conf, self._lbl_ear, self._lbl_light, self._lbl_cal):
            lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; padding: 4px 0;")
            lbl.setWordWrap(True)
            side_card.body().addWidget(lbl)
        side_card.body().addStretch()
        note = QLabel("Preview stays strictly in memory. Zero webcam frames are written to disk.", side_card)
        note.setStyleSheet(f"color: {ACCENT}; font-size: 11px;")
        note.setWordWrap(True)
        side_card.body().addWidget(note)
        main_row.addWidget(side_card, stretch=1)
        lay.addLayout(main_row, stretch=1)

        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._render_frame)
        self._timer.start()

        self._ctrl.telemetry_updated.connect(self._on_telemetry)
        self._ctrl.camera_list_updated.connect(self._populate_cameras)
        self._ctrl.calibration_updated.connect(lambda p: self._lbl_cal.setText(f"Calibration: {p.status.value} ({int(p.progress*100)}%)"))

    def _populate_cameras(self, cams: list) -> None:
        self._cam_combo.blockSignals(True)
        self._cam_combo.clear()
        for c in cams:
            self._cam_combo.addItem(f"[{c.index}] {c.name}", c.index)
        self._cam_combo.blockSignals(False)

    def _on_camera_selected(self, idx: int) -> None:
        if idx >= 0:
            dev_idx = self._cam_combo.itemData(idx)
            if dev_idx is not None:
                self._ctrl.select_camera(int(dev_idx))

    def _on_toggle_preview(self, visible: bool) -> None:
        self._show_preview = visible
        self._ctrl.set_preview_enabled(visible)
        if not visible:
            self._video_lbl.clear()
            self._video_lbl.setText("Preview hidden — monitoring continues in background.")

    def _on_telemetry(self, d: dict) -> None:
        self._lbl_faces.setText(f"Faces: {d['face_count']} (Visitors: {d['unique_visitors']})")
        self._lbl_primary.setText(f"Primary: {d['primary_state']}")
        self._lbl_gaze.setText(f"Gaze: {d['gaze_dir']}")
        y, p = d["yaw_deg"], d["pitch_deg"]
        self._lbl_pose.setText(f"Head Pose: yaw={y:+.1f}° pitch={p:+.1f}°" if (y is not None and p is not None) else "Head Pose: —")
        self._lbl_conf.setText(f"Attention Score: {d['attention_score']:.2f}")
        ear = d["ear"]
        self._lbl_ear.setText(f"EAR: {ear:.3f} | Blinks: {d['blink_count']} ({d['blinks_per_min']:.1f}/m)" if ear is not None else f"Blinks: {d['blink_count']}")
        self._lbl_light.setText(f"Lighting: {d['camera_quality']} (Lum {d['camera_lum']:.0f})")

    def _render_frame(self) -> None:
        if not self._show_preview or not self.isVisible():
            return
        pkt = self._ctrl.get_preview_frame()
        if pkt is None:
            return
        frame = pkt.frame.copy()
        h, w = frame.shape[:2]
        analysis = self._ctrl.get_latest_vision_analysis()
        if analysis is not None:
            for i, face in enumerate(analysis.observation.faces):
                x1, y1, x2, y2 = int(face.box.x1 * w), int(face.box.y1 * h), int(face.box.x2 * w), int(face.box.y2 * h)
                col = (154, 217, 54) if i == 0 else (108, 93, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), col, 2)
                cv2.putText(frame, f"{face.confidence:.2f}", (x1, max(16, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, col, 1, cv2.LINE_AA)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        qimg = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888)
        pm = QPixmap.fromImage(qimg).scaled(self._video_lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._video_lbl.setPixmap(pm)
