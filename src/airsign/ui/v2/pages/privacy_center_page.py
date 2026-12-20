"""Page 11 — Privacy Center (local processing, storage breakdown, retention & self-audit)."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import SUCCESS, TEXT_SECONDARY, WARNING
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class PrivacyCenterPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        hdr = PageHeaderV2("Privacy Center", "Privacy-by-design transparency: local CPU processing, zero frame storage & self-audit.")
        audit_btn = QPushButton("Run Privacy Self-Audit", self)
        audit_btn.setObjectName("v2PrimaryBtn")
        audit_btn.clicked.connect(self._run_audit)
        hdr.actions().addWidget(audit_btn)
        lay.addWidget(hdr)

        guar_card = CardV2(self, variant="v2CardSafe", padding=16)
        gt = QLabel("Local-Only Privacy Guarantees", guar_card)
        gt.setStyleSheet(f"color: {SUCCESS}; font-weight: 700; font-size: 14px;")
        guar_card.body().addWidget(gt)
        gb = QLabel(
            "• Webcam Access: Active only while protection is ON (paused on Win+L / Pause).\n"
            "• Processing: 100% local CPU MediaPipe inference — zero cloud uploads or telemetry.\n"
            "• Storage: Numeric calibration & abstract event metadata only — NEVER saves frames or window titles.\n"
            "• Network Policy: AirSign makes zero outbound requests after installation.",
            guar_card,
        )
        gb.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; line-height: 1.5;")
        gb.setWordWrap(True)
        guar_card.body().addWidget(gb)
        lay.addWidget(guar_card)

        st_card = CardV2(self, padding=16)
        self._storage_lbl = QLabel("Storage usage: calculating...", st_card)
        self._storage_lbl.setStyleSheet(f"color: {TEXT_SECONDARY};")
        st_card.body().addWidget(self._storage_lbl)
        row = QHBoxLayout()
        row.addWidget(QLabel("Retention Period (days):", st_card))
        self._ret_spin = QSpinBox(st_card)
        self._ret_spin.setRange(1, 365)
        self._ret_spin.setValue(self._ctrl.retention_days)
        self._ret_spin.valueChanged.connect(lambda v: self._ctrl.set_general_prefs(retention_days=v))
        clr_btn = QPushButton("Clear Event History", st_card)
        clr_btn.setObjectName("v2DangerBtn")
        clr_btn.clicked.connect(self._clear_and_refresh)
        row.addWidget(self._ret_spin)
        row.addStretch()
        row.addWidget(clr_btn)
        st_card.body().addLayout(row)
        lay.addWidget(st_card)

        aud_card = CardV2(self, padding=16)
        at = QLabel("Privacy Self-Audit Checklist", aud_card)
        at.setObjectName("v2SectionTitle")
        aud_card.body().addWidget(at)
        self._table = QTableWidget(0, 3, aud_card)
        self._table.setHorizontalHeaderLabels(["Check", "Status", "Detail"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        aud_card.body().addWidget(self._table, stretch=1)
        lay.addWidget(aud_card, stretch=1)

        self._refresh_storage()
        self._run_audit()

    def _refresh_storage(self) -> None:
        sz = self._ctrl.storage_breakdown_bytes()
        self._storage_lbl.setText(
            f"Local Data Usage: {sz['total']/1024:.1f} KB total "
            f"(Activity DB: {sz['activity_db']/1024:.1f} KB • Config/State: {sz['config_and_state']/1024:.1f} KB)"
        )

    def _clear_and_refresh(self) -> None:
        self._ctrl.clear_activity()
        self._refresh_storage()

    def _run_audit(self) -> None:
        items = self._ctrl.run_privacy_audit()
        self._table.setRowCount(len(items))
        for r, it in enumerate(items):
            self._table.setItem(r, 0, QTableWidgetItem(it.check))
            st_item = QTableWidgetItem(it.status)
            st_item.setForeground(QColor(SUCCESS if it.status == "PASS" else WARNING))
            self._table.setItem(r, 1, st_item)
            self._table.setItem(r, 2, QTableWidgetItem(it.detail))
        self._refresh_storage()
