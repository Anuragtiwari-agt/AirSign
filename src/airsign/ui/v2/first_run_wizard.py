"""AirSign 2.0 — 10-step First-Run Setup Wizard.

Steps:
  1. Welcome
  2. Privacy explanation
  3. Camera permission and selection
  4. Camera verification
  5. Primary user calibration
  6. Detection sensitivity
  7. Protection preferences
  8. Hotkey setup
  9. Initial test
 10. Finish
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import AutomationMode
from airsign.ui.v2.theme_v2 import (
    ACCENT,
    DANGER,
    SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    build_v2_stylesheet,
    make_brand_icon,
    render_svg_pixmap,
    shutter_frame_svg,
)
from airsign.windows.hotkeys import parse_hotkey_combo

STEP_TITLES: tuple[str, ...] = (
    "Welcome",
    "Privacy Explanation",
    "Camera Permission & Selection",
    "Camera Verification",
    "Primary User Calibration",
    "Detection Sensitivity",
    "Protection Preferences",
    "Hotkey Setup",
    "Initial Test",
    "Finish",
)


def is_first_run_completed(data_dir: Path) -> bool:
    marker = data_dir / "onboarding_v2.json"
    if not marker.exists():
        return False
    try:
        return bool(json.loads(marker.read_text(encoding="utf-8")).get("completed", False))
    except Exception:
        return False


def mark_first_run_completed(data_dir: Path) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    marker = data_dir / "onboarding_v2.json"
    marker.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "completed": True,
                "completed_at_utc_ms": int(time.time() * 1000),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return marker


class FirstRunWizardV2(QDialog):
    """Guided 10-step onboarding wizard persisting choices directly to AirSignV2Controller."""

    def __init__(self, controller: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self.setWindowTitle("AirSign 2.0 — First-Run Setup")
        self.setWindowIcon(make_brand_icon())
        self.setMinimumSize(640, 480)
        self.setStyleSheet(build_v2_stylesheet())

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)

        # Progress header
        self._step_lbl = QLabel("", self)
        self._step_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 11px; font-weight: 700; letter-spacing: 0.8px;")
        self._prog = QProgressBar(self)
        self._prog.setRange(1, len(STEP_TITLES))
        self._prog.setTextVisible(False)
        self._prog.setFixedHeight(6)
        lay.addWidget(self._step_lbl)
        lay.addWidget(self._prog)

        self._stack = QStackedWidget(self)
        self._build_steps()
        lay.addWidget(self._stack, stretch=1)

        # Navigation buttons
        nav = QHBoxLayout()
        self._back_btn = QPushButton("Back", self)
        self._back_btn.setObjectName("v2SecondaryBtn")
        self._back_btn.clicked.connect(self._go_back)
        self._next_btn = QPushButton("Next", self)
        self._next_btn.setObjectName("v2PrimaryBtn")
        self._next_btn.clicked.connect(self._go_next)
        skip_btn = QPushButton("Skip Setup", self)
        skip_btn.setObjectName("v2SecondaryBtn")
        skip_btn.clicked.connect(self._finish)
        nav.addWidget(skip_btn)
        nav.addStretch()
        nav.addWidget(self._back_btn)
        nav.addWidget(self._next_btn)
        lay.addLayout(nav)

        self._set_step(0)

    def _page(self, title: str, body_text: str) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget(self._stack)
        vl = QVBoxLayout(w)
        vl.setContentsMargins(12, 16, 12, 12)
        vl.setSpacing(12)
        t = QLabel(title, w)
        t.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {TEXT_PRIMARY};")
        b = QLabel(body_text, w)
        b.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 13px;")
        b.setWordWrap(True)
        vl.addWidget(t)
        vl.addWidget(b)
        return w, vl

    def _build_steps(self) -> None:
        # 1. Welcome
        w, vl = self._page(
            "Welcome to AirSign 2.0",
            "AirSign is your offline Windows desktop privacy shield that detects potential shoulder-surfing, "
            "tracks attention, and recognizes quick hand gestures locally on your CPU.",
        )
        logo = QLabel(w)
        logo.setPixmap(render_svg_pixmap(shutter_frame_svg(), 76))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vl.addWidget(logo)
        vl.addStretch()
        self._stack.addWidget(w)

        # 2. Privacy Explanation
        w, vl = self._page(
            "100% Local Privacy by Design",
            "• All MediaPipe vision inference runs offline on your CPU.\n"
            "• Webcam frames stay strictly in memory and are NEVER saved or uploaded.\n"
            "• Zero cloud APIs, zero telemetry, and zero global keystroke hooks.\n"
            "• Activity History stores minimal event metadata only (no window titles).",
        )
        badge = QLabel("VERIFIED: OFFLINE • ZERO FRAME STORAGE • STANDARD USER ONLY", w)
        badge.setStyleSheet(f"color: {SUCCESS}; font-weight: 700; font-size: 12px;")
        vl.addWidget(badge)
        vl.addStretch()
        self._stack.addWidget(w)

        # 3. Camera Permission & Selection
        w, vl = self._page(
            "Camera Permission & Selection",
            "Allow AirSign to read your webcam locally while protection is active and select your preferred camera.",
        )
        self._cam_combo = QComboBox(w)
        self._cam_combo.addItem("[0] Default System Camera", 0)
        scan_btn = QPushButton("Scan Cameras", w)
        scan_btn.setObjectName("v2SecondaryBtn")
        scan_btn.clicked.connect(self._scan_cameras)
        row = QHBoxLayout()
        row.addWidget(self._cam_combo, stretch=1)
        row.addWidget(scan_btn)
        vl.addLayout(row)
        vl.addStretch()
        self._stack.addWidget(w)

        # 4. Camera Verification
        w, vl = self._page(
            "Camera Verification",
            "Confirm your selected camera can initialize cleanly before continuing.",
        )
        self._cam_status = QLabel("Click 'Verify Camera' to probe availability.", w)
        self._cam_status.setStyleSheet(f"color: {TEXT_SECONDARY};")
        vbtn = QPushButton("Verify Camera", w)
        vbtn.setObjectName("v2SecondaryBtn")
        vbtn.clicked.connect(self._verify_camera)
        vl.addWidget(self._cam_status)
        vl.addWidget(vbtn, alignment=Qt.AlignmentFlag.AlignLeft)
        vl.addStretch()
        self._stack.addWidget(w)

        # 5. Primary User Calibration
        w, vl = self._page(
            "Primary User Calibration",
            "Sit naturally facing your screen with only your face visible. Calibration anchors your position "
            "and neutral head pose so AirSign never assumes the largest face is you. You can recalibrate anytime.",
        )
        self._cal_status = QLabel("Status: Ready (optional during setup)", w)
        self._cal_status.setStyleSheet(f"color: {ACCENT}; font-weight: 600;")
        cbtn = QPushButton("Start Calibration", w)
        cbtn.setObjectName("v2SecondaryBtn")
        cbtn.clicked.connect(self._start_cal)
        vl.addWidget(self._cal_status)
        vl.addWidget(cbtn, alignment=Qt.AlignmentFlag.AlignLeft)
        vl.addStretch()
        self._stack.addWidget(w)

        # 6. Detection Sensitivity
        w, vl = self._page(
            "Detection Sensitivity",
            "Choose a starting protection mode and target CPU frame rate.",
        )
        form = QFormLayout()
        self._mode_combo = QComboBox(w)
        self._mode_combo.addItem("Work Mode (Balanced)", AutomationMode.WORK)
        self._mode_combo.addItem("Strict Mode (High Sensitivity)", AutomationMode.STRICT)
        self._mode_combo.addItem("Meeting Mode (Relaxed)", AutomationMode.MEETING)
        self._mode_combo.addItem("Presentation Mode", AutomationMode.PRESENTATION)
        self._mode_combo.addItem("Maximum Privacy Mode", AutomationMode.MAXIMUM_PRIVACY)
        self._fps_spin = QSpinBox(w)
        self._fps_spin.setRange(5, 30)
        self._fps_spin.setValue(15)
        form.addRow("Starting Profile", self._mode_combo)
        form.addRow("Target Processing FPS", self._fps_spin)
        vl.addLayout(form)
        vl.addStretch()
        self._stack.addWidget(w)

        # 7. Protection Preferences
        w, vl = self._page(
            "Protection Preferences",
            "Configure which automated interventions AirSign is permitted to execute.",
        )
        self._chk_dim = QCheckBox("Allow automatic screen dimming (Level 2)", w)
        self._chk_dim.setChecked(True)
        self._chk_shield = QCheckBox("Allow automatic fullscreen Privacy Shield (Level 3)", w)
        self._chk_shield.setChecked(True)
        self._chk_autolock = QCheckBox("Allow automatic Windows Lock at Level 4 (explicit opt-in)", w)
        self._chk_autolock.setStyleSheet(f"color: {DANGER}; font-weight: 600;")
        self._chk_autolock.setChecked(False)
        for chk in (self._chk_dim, self._chk_shield, self._chk_autolock):
            vl.addWidget(chk)
        vl.addStretch()
        self._stack.addWidget(w)

        # 8. Hotkey Setup
        w, vl = self._page(
            "Global Hotkey Setup",
            "AirSign uses documented Windows RegisterHotKey (no keystroke logging). Verify your shortcuts:",
        )
        hf = QFormLayout()
        self._hk_panic = QLineEdit("Ctrl+Alt+Shift+P", w)
        self._hk_recover = QLineEdit("Ctrl+Alt+Shift+D", w)
        self._hk_lock = QLineEdit("Ctrl+Alt+Shift+L", w)
        self._hk_pause = QLineEdit("Ctrl+Alt+Shift+S", w)
        hf.addRow("Instant Shield", self._hk_panic)
        hf.addRow("Recover Screen", self._hk_recover)
        hf.addRow("Lock Windows", self._hk_lock)
        hf.addRow("Pause / Resume", self._hk_pause)
        vl.addLayout(hf)
        self._hk_status = QLabel("", w)
        self._hk_status.setStyleSheet(f"color: {SUCCESS}; font-size: 12px;")
        val_btn = QPushButton("Validate Hotkeys", w)
        val_btn.setObjectName("v2SecondaryBtn")
        val_btn.clicked.connect(self._validate_hotkeys)
        vl.addWidget(val_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        vl.addWidget(self._hk_status)
        vl.addStretch()
        self._stack.addWidget(w)

        # 9. Initial Test
        w, vl = self._page(
            "Initial Protection Test",
            "Test the fullscreen Privacy Shield overlay and immediately verify you can recover control.",
        )
        trow = QHBoxLayout()
        test_btn = QPushButton("Test Privacy Shield", w)
        test_btn.setObjectName("v2PrimaryBtn")
        test_btn.clicked.connect(self._ctrl.trigger_manual_shield)
        rec_btn = QPushButton("Recover Screen", w)
        rec_btn.setObjectName("v2SecondaryBtn")
        rec_btn.clicked.connect(self._ctrl.recover_screen)
        trow.addWidget(test_btn)
        trow.addWidget(rec_btn)
        trow.addStretch()
        vl.addLayout(trow)
        vl.addStretch()
        self._stack.addWidget(w)

        # 10. Finish
        w, vl = self._page(
            "You're All Set!",
            "AirSign 2.0 is configured and ready. Toggle Protection ON from the Overview dashboard or "
            "launch Quick Shield anytime from the System Tray.",
        )
        done_lbl = QLabel("Click Finish to save your preferences and open AirSign 2.0.", w)
        done_lbl.setStyleSheet(f"color: {SUCCESS}; font-weight: 600;")
        vl.addWidget(done_lbl)
        vl.addStretch()
        self._stack.addWidget(w)

    @property
    def current_step(self) -> int:
        return self._stack.currentIndex()

    @property
    def step_count(self) -> int:
        return self._stack.count()

    def _set_step(self, idx: int) -> None:
        idx = max(0, min(len(STEP_TITLES) - 1, idx))
        self._stack.setCurrentIndex(idx)
        self._step_lbl.setText(f"STEP {idx + 1} OF {len(STEP_TITLES)} — {STEP_TITLES[idx].upper()}")
        self._prog.setValue(idx + 1)
        self._back_btn.setEnabled(idx > 0)
        self._next_btn.setText("Finish" if idx == len(STEP_TITLES) - 1 else "Next")

    def _go_back(self) -> None:
        self._set_step(self._stack.currentIndex() - 1)

    def _go_next(self) -> None:
        if self._stack.currentIndex() >= len(STEP_TITLES) - 1:
            self._finish()
        else:
            self._set_step(self._stack.currentIndex() + 1)

    def _scan_cameras(self) -> None:
        cams = self._ctrl.refresh_cameras()
        self._cam_combo.clear()
        if not cams:
            self._cam_combo.addItem("[0] Default System Camera", 0)
        for c in cams:
            self._cam_combo.addItem(f"[{c.index}] {c.name}", c.index)

    def _verify_camera(self) -> None:
        idx = int(self._cam_combo.currentData() or 0)
        self._ctrl.select_camera(idx)
        cams = self._ctrl.refresh_cameras()
        if cams:
            self._cam_status.setText(f"OK — Detected {len(cams)} camera(s). Selected index [{idx}].")
            self._cam_status.setStyleSheet(f"color: {SUCCESS}; font-weight: 600;")
        else:
            self._cam_status.setText("No webcam detected right now — you can finish setup and connect one later.")
            self._cam_status.setStyleSheet(f"color: {TEXT_SECONDARY};")

    def _start_cal(self) -> None:
        prog = self._ctrl.start_calibration()
        self._cal_status.setText(f"Calibration: {prog.status.value} — {prog.message}")

    def _validate_hotkeys(self) -> bool:
        try:
            for edit in (self._hk_panic, self._hk_recover, self._hk_lock, self._hk_pause):
                parse_hotkey_combo(edit.text().strip())
            self._hk_status.setText("All hotkey combinations are valid.")
            self._hk_status.setStyleSheet(f"color: {SUCCESS}; font-weight: 600;")
            return True
        except Exception as exc:
            self._hk_status.setText(f"Invalid hotkey: {exc}")
            self._hk_status.setStyleSheet(f"color: {DANGER}; font-weight: 600;")
            return False

    def _finish(self) -> None:
        # Apply chosen settings safely
        mode = self._mode_combo.currentData()
        if isinstance(mode, AutomationMode):
            self._ctrl.set_mode(mode)
        vcfg = self._ctrl.vision_config
        self._ctrl.update_vision_config(replace(vcfg, camera=replace(vcfg.camera, target_fps=self._fps_spin.value())))
        perms = self._ctrl.automation.permissions
        self._ctrl.set_permissions(
            replace(
                perms,
                allow_auto_dimming=self._chk_dim.isChecked(),
                allow_auto_shield=self._chk_shield.isChecked(),
                allow_auto_emergency_lock=self._chk_autolock.isChecked(),
            )
        )
        mark_first_run_completed(self._ctrl.data_dir)
        self.accept()
