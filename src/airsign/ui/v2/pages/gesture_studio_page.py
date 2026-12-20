"""Page 7 — Gesture Studio (all 5 AirSign 2.0 gestures, actions, dwell, cooldown & live meter)."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import GestureType
from airsign.ui.v2.theme_v2 import ACCENT, TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2

_GESTURE_LIST = (
    (GestureType.OPEN_PALM, "Open Palm", "Upright spread hand — ideal instant shield"),
    (GestureType.TWO_FINGERS, "Two Fingers", "Peace / V sign — pause or toggle monitoring"),
    (GestureType.THUMBS_UP, "Thumbs Up", "Optional custom acknowledgement trigger"),
    (GestureType.CLOSED_FIST, "Closed Fist", "Compact shield gesture"),
    (GestureType.HAND_WAVE, "Hand Wave", "Oscillating horizontal wrist motion"),
)


class GestureStudioPageV2(QWidget):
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

        lay.addWidget(PageHeaderV2("Gesture Studio", "Live gesture meter, action mapping, sensitivity, dwell duration & cooldowns for all 5 gestures."))

        # Live Gesture Preview Card
        live_card = CardV2(self, padding=16)
        self._live_lbl = QLabel("Live Gesture: NONE  |  Confidence: 0.00  |  Wave Reversals: 0", live_card)
        self._live_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 14px; font-weight: 700;")
        self._dwell_bar = QProgressBar(live_card)
        self._dwell_bar.setRange(0, 100)
        self._dwell_bar.setFormat("Activation Dwell: %v%")
        live_card.body().addWidget(self._live_lbl)
        live_card.body().addWidget(self._dwell_bar)
        lay.addWidget(live_card)

        # Per-gesture bindings
        bind_card = CardV2(self, padding=16)
        bt = QLabel("Gesture Actions", bind_card)
        bt.setObjectName("v2SectionTitle")
        bind_card.body().addWidget(bt)
        for gtype, title, desc in _GESTURE_LIST:
            binding = self._ctrl.gesture_bindings[gtype]
            row = QHBoxLayout()
            chk = QCheckBox(title, bind_card)
            chk.setChecked(binding.enabled)
            info = QLabel(desc, bind_card)
            info.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
            combo = QComboBox(bind_card)
            combo.addItems(["PRIVACY_SHIELD", "LOCK_OS", "TOGGLE_PAUSE", "NONE"])
            combo.setCurrentText(binding.action)
            chk.toggled.connect(lambda checked, g=gtype, c=combo: self._ctrl.set_gesture_binding(g, checked, c.currentText()))
            combo.currentTextChanged.connect(lambda act, g=gtype, k=chk: self._ctrl.set_gesture_binding(g, k.isChecked(), act))
            row.addWidget(chk, stretch=1)
            row.addWidget(info, stretch=2)
            row.addWidget(combo)
            bind_card.body().addLayout(row)
        lay.addWidget(bind_card)

        # Timing & Sensitivity
        t_card = CardV2(self, padding=16)
        form = QFormLayout()
        gc = self._ctrl.gesture_config
        self._conf = QDoubleSpinBox(t_card)
        self._conf.setRange(0.40, 0.95)
        self._conf.setSingleStep(0.05)
        self._conf.setValue(gc.min_hand_confidence)
        form.addRow("Minimum Hand Confidence", self._conf)
        self._dwell = QDoubleSpinBox(t_card)
        self._dwell.setRange(0.15, 2.00)
        self._dwell.setSingleStep(0.05)
        self._dwell.setValue(gc.dwell_time_s)
        form.addRow("Activation Dwell Duration (s)", self._dwell)
        self._cooldown = QDoubleSpinBox(t_card)
        self._cooldown.setRange(0.5, 10.0)
        self._cooldown.setSingleStep(0.5)
        self._cooldown.setValue(gc.cooldown_s)
        form.addRow("Gesture Cooldown (s)", self._cooldown)
        t_card.body().addLayout(form)
        apply_btn = QPushButton("Apply Gesture Tuning", t_card)
        apply_btn.setObjectName("v2PrimaryBtn")
        apply_btn.clicked.connect(
            lambda: self._ctrl.update_gesture_config(
                replace(
                    self._ctrl.gesture_config,
                    min_hand_confidence=self._conf.value(),
                    dwell_time_s=self._dwell.value(),
                    cooldown_s=self._cooldown.value(),
                )
            )
        )
        t_card.body().addWidget(apply_btn)
        lay.addWidget(t_card)
        lay.addStretch()

        self._ctrl.telemetry_updated.connect(self._on_telemetry)

    def _on_telemetry(self, d: dict) -> None:
        self._live_lbl.setText(f"Live Gesture: {d['gesture']}  |  Confidence: {d['gesture_conf']:.2f}  |  Wave Reversals: {d['wave_reversals']}")
        self._dwell_bar.setValue(int(round(float(d["gesture_dwell"]) * 100.0)))
