"""Live Monitor page — real webcam preview, CV overlays, gaze compass, camera selector & calibration."""

from __future__ import annotations

from dataclasses import replace

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController, LiveSnapshot
from airsign.core.enums import CalibrationStatus
from airsign.core.events import CalibrationProgress, CameraDeviceInfo
from airsign.ui.theme import ACCENT, DANGER, SUCCESS, WARNING
from airsign.ui.widgets import GazeCompassWidget, GlassCard, StatusPill, ToggleSwitch
from airsign.vision.overlay_draw import draw_analysis_overlay


class LiveMonitorPage(QWidget):
    """Real-time CV preview with toggleable layers and CPU-saving hide-preview switch."""

    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._preview_hidden = controller.config.general.hide_preview_by_default
        self._cal_progress: CalibrationProgress | None = None
        self._build_ui()

        self._ctrl.snapshotUpdated.connect(self.update_snapshot)
        self._ctrl.camerasDiscovered.connect(self._populate_cameras)
        self._ctrl.calibrationUpdated.connect(self._on_cal_progress)

        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(66)  # ~15 Hz preview cap (never blocks UI)
        self._frame_timer.timeout.connect(self._refresh_frame)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        t_col = QVBoxLayout()
        t = QLabel("Live Monitor", self)
        t.setObjectName("pageTitle")
        s = QLabel("Local preview only — webcam frames are never recorded or uploaded", self)
        s.setObjectName("pageSubtitle")
        t_col.addWidget(t)
        t_col.addWidget(s)
        hdr.addLayout(t_col)
        hdr.addStretch()

        self._hide_lbl = QLabel("Show Preview", self)
        self._hide_lbl.setObjectName("muted")
        self._preview_toggle = ToggleSwitch(not self._preview_hidden, parent=self)
        self._preview_toggle.setAccessibleName("Toggle live camera preview")
        self._preview_toggle.toggled.connect(self._on_preview_toggled)
        hdr.addWidget(self._hide_lbl)
        hdr.addWidget(self._preview_toggle)
        root.addLayout(hdr)

        # Main split: Preview Canvas (left) + Live Controls/Gaze Panel (right)
        split = QHBoxLayout()
        split.setSpacing(16)

        preview_card = GlassCard(self, padding=12)
        self._video_label = QLabel("Preview paused or camera initializing...", preview_card)
        self._video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video_label.setMinimumSize(560, 380)
        self._video_label.setStyleSheet(
            "background-color: #070D19; border: 1px solid rgba(147,164,186,40); border-radius: 10px; color: #93A4BA; font-size: 13px;"
        )
        preview_card.body().addWidget(self._video_label, stretch=1)

        # Overlay layer toggles
        toggles = QHBoxLayout()
        self._cb_faces = QCheckBox("Face Boxes", preview_card)
        self._cb_faces.setChecked(True)
        self._cb_gaze = QCheckBox("Gaze / Eyes", preview_card)
        self._cb_gaze.setChecked(True)
        self._cb_hands = QCheckBox("Hand Landmarks", preview_card)
        self._cb_hands.setChecked(True)
        self._cb_hud = QCheckBox("HUD Overlay", preview_card)
        self._cb_hud.setChecked(True)
        for cb in (self._cb_faces, self._cb_gaze, self._cb_hands, self._cb_hud):
            toggles.addWidget(cb)
        toggles.addStretch()
        preview_card.body().addLayout(toggles)
        split.addWidget(preview_card, stretch=3)

        # Right side diagnostic panel
        side = QVBoxLayout()
        side.setSpacing(14)

        cam_card = GlassCard(self, padding=16)
        cam_title = QLabel("Camera & Calibration", cam_card)
        cam_title.setObjectName("sectionTitle")
        cam_card.body().addWidget(cam_title)

        self._cam_combo = QComboBox(cam_card)
        self._cam_combo.setAccessibleName("Select webcam device")
        self._cam_combo.currentIndexChanged.connect(self._on_camera_selected)
        cam_card.body().addWidget(self._cam_combo)

        rescan_btn = QPushButton("Rescan Cameras", cam_card)
        rescan_btn.setObjectName("secondaryBtn")
        rescan_btn.clicked.connect(self._ctrl.refresh_cameras_async)
        cam_card.body().addWidget(rescan_btn)

        self._cal_btn = QPushButton("Calibrate Primary User", cam_card)
        self._cal_btn.setObjectName("primaryBtn")
        self._cal_btn.clicked.connect(self._ctrl.start_calibration)
        cam_card.body().addWidget(self._cal_btn)

        self._cal_bar = QProgressBar(cam_card)
        self._cal_bar.setRange(0, 100)
        self._cal_bar.setValue(0)
        self._cal_bar.setVisible(False)
        cam_card.body().addWidget(self._cal_bar)

        self._cal_msg = QLabel("Not calibrated yet.", cam_card)
        self._cal_msg.setObjectName("muted")
        self._cal_msg.setWordWrap(True)
        cam_card.body().addWidget(self._cal_msg)
        side.addWidget(cam_card)

        gaze_card = GlassCard(self, padding=16)
        gaze_title = QLabel("Gaze & Confidence", gaze_card)
        gaze_title.setObjectName("sectionTitle")
        gaze_card.body().addWidget(gaze_title)

        self._compass = GazeCompassWidget(gaze_card)
        gaze_card.body().addWidget(self._compass, alignment=Qt.AlignmentFlag.AlignCenter)

        self._gaze_pill = StatusPill("UNCERTAIN", WARNING, gaze_card)
        gaze_card.body().addWidget(self._gaze_pill, alignment=Qt.AlignmentFlag.AlignCenter)

        self._conf_lbl = QLabel("Face Conf: —  |  EAR: —", gaze_card)
        self._conf_lbl.setObjectName("muted")
        self._conf_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gaze_card.body().addWidget(self._conf_lbl)

        self._note_lbl = QLabel("Coarse head-pose estimate (not exact screen fixation).", gaze_card)
        self._note_lbl.setStyleSheet("color: #667A94; font-size: 11px;")
        self._note_lbl.setWordWrap(True)
        self._note_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gaze_card.body().addWidget(self._note_lbl)
        side.addWidget(gaze_card)

        side.addStretch()
        split.addLayout(side, stretch=1)
        root.addLayout(split, stretch=1)

        self._populate_cameras(self._ctrl.discovered_cameras)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._preview_hidden:
            self._ctrl.set_live_preview_enabled(True)
            self._frame_timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        # Save CPU: stop GUI rendering & frame copies immediately when user leaves Live Monitor!
        self._frame_timer.stop()
        self._ctrl.set_live_preview_enabled(False)

    def set_window_minimized(self, minimized: bool) -> None:
        """Explicitly pause preview frame copies when the main window is minimized to taskbar."""
        if minimized:
            self._frame_timer.stop()
            self._ctrl.set_live_preview_enabled(False)
        elif self.isVisible() and not self._preview_hidden:
            self._ctrl.set_live_preview_enabled(True)
            self._frame_timer.start()

    def _on_preview_toggled(self, show: bool) -> None:
        self._preview_hidden = not show
        cfg = self._ctrl.config
        self._ctrl.apply_config(replace(cfg, general=replace(cfg.general, hide_preview_by_default=self._preview_hidden)))
        self._ctrl.set_live_preview_enabled(show)
        if show:
            self._frame_timer.start()
        else:
            self._frame_timer.stop()
            self._video_label.clear()
            self._video_label.setText("Preview hidden — background monitoring remains active to save CPU.")

    def _populate_cameras(self, cameras: list[CameraDeviceInfo]) -> None:
        self._cam_combo.blockSignals(True)
        self._cam_combo.clear()
        current_idx = self._ctrl.config.vision.camera.device_index
        if not cameras:
            self._cam_combo.addItem("No cameras found", -1)
        else:
            sel = 0
            for i, cam in enumerate(cameras):
                self._cam_combo.addItem(f"[{cam.index}] {cam.name}", cam.index)
                if cam.index == current_idx:
                    sel = i
            self._cam_combo.setCurrentIndex(sel)
        self._cam_combo.blockSignals(False)

    def _on_camera_selected(self, pos: int) -> None:
        idx = self._cam_combo.itemData(pos)
        if idx is None or idx < 0:
            return
        name = self._cam_combo.itemText(pos)
        cfg = self._ctrl.config
        new_cam = replace(cfg.vision.camera, device_index=int(idx), device_name=name)
        self._ctrl.apply_config(replace(cfg, vision=replace(cfg.vision, camera=new_cam)))

    def _on_cal_progress(self, prog: CalibrationProgress) -> None:
        self._cal_progress = prog
        self._cal_bar.setVisible(prog.status in (CalibrationStatus.WAITING_FOR_SINGLE_FACE, CalibrationStatus.SAMPLING))
        self._cal_bar.setValue(int(prog.progress * 100))
        self._cal_msg.setText(prog.message)

    def _refresh_frame(self) -> None:
        if self._preview_hidden:
            return
        frame, analysis = self._ctrl.get_preview_frame_and_analysis()
        if frame is None:
            return
        annotated = draw_analysis_overlay(
            frame,
            analysis,
            show_faces=self._cb_faces.isChecked(),
            show_gaze=self._cb_gaze.isChecked(),
            show_hands=self._cb_hands.isChecked(),
            show_hud=self._cb_hud.isChecked(),
            cal_progress=self._cal_progress,
            title="Live Monitor",
        )
        rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pm = QPixmap.fromImage(qimg).scaled(
            self._video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._video_label.setPixmap(pm)

    def update_snapshot(self, s: LiveSnapshot) -> None:
        self._compass.set_pose(s.yaw_rel_deg, s.pitch_rel_deg, s.gaze_direction)
        g_col = SUCCESS if s.gaze_direction.value == "LOOKING_AT_SCREEN" else (
            WARNING if s.gaze_direction.value == "UNCERTAIN" else DANGER
        )
        self._gaze_pill.set_state(s.gaze_direction.value.replace("_", " "), g_col)
        ear_txt = f"{s.ear:.2f}" if s.ear is not None else "—"
        conf_txt = f"{s.face_confidence:.0%}" if s.face_confidence > 0 else "—"
        self._conf_lbl.setText(f"Face Conf: {conf_txt}  |  EAR: {ear_txt}")
        if s.calibrated and (self._cal_progress is None or self._cal_progress.status != CalibrationStatus.SAMPLING):
            cal = self._ctrl.config.vision.calibration
            self._cal_msg.setText(f"Calibrated ({cal.lighting_condition.value} light) · {cal.camera_alignment_hint}")
            self._cal_msg.setStyleSheet(f"color: {ACCENT}; font-size: 12px;")
