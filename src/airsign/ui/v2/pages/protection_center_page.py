"""Page 5 — Protection Center (Levels 0-4, Overlay, Multi-monitor, Dimming, Lock & Emergency)."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import OverlayStyle
from airsign.protection.overlay_v2 import SECURE_DESKTOP_LIMITATIONS
from airsign.ui.v2.theme_v2 import DANGER, TEXT_SECONDARY, WARNING
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class ProtectionCenterPageV2(QWidget):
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

        hdr = PageHeaderV2("Protection Center", "Configure tiered protection levels, fullscreen overlay, multi-monitor dimming & OS lock permissions.")
        test_btn = QPushButton("Test Shield", self)
        test_btn.setObjectName("v2SecondaryBtn")
        test_btn.clicked.connect(self._ctrl.trigger_manual_shield)
        lock_btn = QPushButton("Lock Now", self)
        lock_btn.setObjectName("v2DangerBtn")
        lock_btn.clicked.connect(self._ctrl.lock_workstation_now)
        hdr.actions().addWidget(test_btn)
        hdr.actions().addWidget(lock_btn)
        lay.addWidget(hdr)

        # Tier Legend
        tier_card = CardV2(self, padding=14)
        tt = QLabel("Protection Escalation Levels", tier_card)
        tt.setObjectName("v2SectionTitle")
        tier_card.body().addWidget(tt)
        levels_lbl = QLabel(
            "LEVEL 0 (0–24): Monitoring  •  LEVEL 1 (25–49): Warning  •  LEVEL 2 (50–74): Screen Dimming  •  "
            "LEVEL 3 (75–100): Privacy Shield  •  LEVEL 4: Emergency Action (explicit opt-in only)",
            tier_card,
        )
        levels_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        levels_lbl.setWordWrap(True)
        tier_card.body().addWidget(levels_lbl)
        lay.addWidget(tier_card)

        # Overlay & Permissions Form
        card = CardV2(self, padding=18)
        form = QFormLayout()
        form.setSpacing(12)
        ocfg = self._ctrl.overlay_config
        perms = self._ctrl.automation.permissions

        self._chk_overlay = QCheckBox("Enable automatic Privacy Shield (Level 3)", card)
        self._chk_overlay.setChecked(perms.allow_auto_shield)
        form.addRow("Fullscreen Overlay", self._chk_overlay)

        self._chk_multi = QCheckBox("Cover all connected displays", card)
        self._chk_multi.setChecked(ocfg.multi_monitor)
        form.addRow("Multi-Monitor", self._chk_multi)

        self._style = QComboBox(card)
        for st in (OverlayStyle.FROSTED_NAVY, OverlayStyle.MINIMAL_SHIELD, OverlayStyle.OPAQUE_BLACK):
            self._style.addItem(st.value.replace("_", " ").title(), st)
        form.addRow("Overlay Style", self._style)

        self._opacity = QSlider(Qt.Orientation.Horizontal, card)
        self._opacity.setRange(35, 100)
        self._opacity.setValue(int(ocfg.opacity * 100))
        form.addRow("Overlay / Dimming Opacity (%)", self._opacity)

        self._msg_edit = QLineEdit(ocfg.custom_message, card)
        form.addRow("Custom Privacy Message", self._msg_edit)

        self._chk_dim = QCheckBox("Enable automatic click-through dimming (Level 2)", card)
        self._chk_dim.setChecked(perms.allow_auto_dimming)
        form.addRow("Screen Dimming", self._chk_dim)

        self._rec_delay = QDoubleSpinBox(card)
        self._rec_delay.setRange(0.5, 15.0)
        self._rec_delay.setValue(self._ctrl.automation.active_profile().risk_config.recovery_countdown_s)
        form.addRow("Recovery Delay Countdown (s)", self._rec_delay)

        self._chk_autolock = QCheckBox("Allow automatic Windows Lock at Level 4 (explicit opt-in)", card)
        self._chk_autolock.setChecked(perms.allow_auto_emergency_lock)
        self._chk_autolock.setStyleSheet(f"color: {DANGER}; font-weight: 600;")
        form.addRow("Emergency Auto-Lock", self._chk_autolock)

        card.body().addLayout(form)
        row = QHBoxLayout()
        row.addStretch()
        apply_btn = QPushButton("Save Protection Settings", card)
        apply_btn.setObjectName("v2PrimaryBtn")
        apply_btn.clicked.connect(self._apply)
        row.addWidget(apply_btn)
        card.body().addLayout(row)
        lay.addWidget(card)

        # Honest Secure Desktop / UAC disclosure
        lim_card = CardV2(self, variant="v2CardWarn", padding=14)
        lt = QLabel("Documented Windows Platform Limitations", lim_card)
        lt.setStyleSheet(f"color: {WARNING}; font-weight: 700;")
        lim_card.body().addWidget(lt)
        lb = QLabel("\n".join(f"• {s}" for s in SECURE_DESKTOP_LIMITATIONS), lim_card)
        lb.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        lb.setWordWrap(True)
        lim_card.body().addWidget(lb)
        lay.addWidget(lim_card)
        lay.addStretch()

    def _apply(self) -> None:
        ocfg = replace(
            self._ctrl.overlay_config,
            style=self._style.currentData(),
            opacity=self._opacity.value() / 100.0,
            multi_monitor=self._chk_multi.isChecked(),
            custom_message=self._msg_edit.text().strip() or "Privacy Shield Active",
        )
        self._ctrl.update_overlay_config(ocfg)
        cur_p = self._ctrl.automation.permissions
        self._ctrl.set_permissions(
            replace(
                cur_p,
                allow_auto_dimming=self._chk_dim.isChecked(),
                allow_auto_shield=self._chk_overlay.isChecked(),
                allow_auto_emergency_lock=self._chk_autolock.isChecked(),
            )
        )
