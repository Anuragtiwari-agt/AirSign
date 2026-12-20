"""Gestures & Hotkeys Settings page — palm gesture controls, live dwell preview, and Win32 hotkeys."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController, LiveSnapshot
from airsign.core.enums import GestureSensitivity, GestureType
from airsign.core.protection_types import HotkeyConfig
from airsign.ui.theme import ACCENT, DANGER, SUCCESS, WARNING
from airsign.ui.widgets import GlassCard, HotkeyCaptureEdit, StatusPill, ToggleSwitch


class GesturesPage(QWidget):
    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._hk_badges: dict[str, StatusPill] = {}
        self._build_ui()
        self._load_values()
        self._ctrl.configChanged.connect(lambda _c: self._load_values())
        self._ctrl.hotkeysUpdated.connect(self._update_hk_badges)
        self._ctrl.snapshotUpdated.connect(self._update_gesture_preview)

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

        t = QLabel("Gestures & Hotkeys", body)
        t.setObjectName("pageTitle")
        s = QLabel("Configure instant open-palm privacy activation and system-wide keyboard shortcuts", body)
        s.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(s)

        # Palm Gesture card
        g_card = GlassCard(body)
        g_title = QLabel("Open-Palm Privacy Gesture", g_card)
        g_title.setObjectName("sectionTitle")
        g_card.body().addWidget(g_title)

        en_row = QHBoxLayout()
        en_row.addWidget(QLabel("Enable Open-Palm Instant Trigger", g_card))
        en_row.addStretch()
        self._g_toggle = ToggleSwitch(parent=g_card)
        self._g_toggle.setAccessibleName("Enable palm gesture activation")
        en_row.addWidget(self._g_toggle)
        g_card.body().addLayout(en_row)

        sens_row = QHBoxLayout()
        sens_row.addWidget(QLabel("Gesture Sensitivity", g_card))
        self._sens_combo = QComboBox(g_card)
        self._sens_combo.addItem("Low (Strict — fewest accidental triggers)", GestureSensitivity.LOW)
        self._sens_combo.addItem("Medium (Balanced default)", GestureSensitivity.MEDIUM)
        self._sens_combo.addItem("High (Fastest response)", GestureSensitivity.HIGH)
        sens_row.addWidget(self._sens_combo, stretch=1)
        g_card.body().addLayout(sens_row)

        dw_row = QHBoxLayout()
        dw_row.addWidget(QLabel("Hold Duration (Dwell)", g_card))
        self._dw_slider = QSlider(Qt.Orientation.Horizontal, g_card)
        self._dw_slider.setRange(20, 120)
        self._dw_lbl = QLabel("0.45s", g_card)
        self._dw_lbl.setStyleSheet("color: #55C8FF; font-weight: 600;")
        self._dw_slider.valueChanged.connect(lambda v: self._dw_lbl.setText(f"{v / 100:.2f}s"))
        dw_row.addWidget(self._dw_slider, stretch=1)
        dw_row.addWidget(self._dw_lbl)
        g_card.body().addLayout(dw_row)

        # Live Gesture Preview Bar
        prev_card = GlassCard(g_card, object_name="glassCardHighlight", padding=14, shadow=False)
        p_row = QHBoxLayout()
        self._g_state_lbl = QLabel("Gesture Preview: Raise an upright open palm toward webcam", prev_card)
        self._g_state_lbl.setObjectName("muted")
        self._g_pill = StatusPill("READY", ACCENT, prev_card)
        p_row.addWidget(self._g_state_lbl, stretch=1)
        p_row.addWidget(self._g_pill)
        prev_card.body().addLayout(p_row)
        self._g_bar = QProgressBar(prev_card)
        self._g_bar.setRange(0, 100)
        self._g_bar.setValue(0)
        prev_card.body().addWidget(self._g_bar)
        g_card.body().addWidget(prev_card)
        root.addWidget(g_card)

        # Global Hotkeys card
        hk_card = GlassCard(body)
        hk_title = QLabel("Global Keyboard Shortcuts (Win32 RegisterHotKey)", hk_card)
        hk_title.setObjectName("sectionTitle")
        hk_card.body().addWidget(hk_title)

        hk_note = QLabel("Click any field and press a new key combination. AirSign never logs regular typing.", hk_card)
        hk_note.setObjectName("muted")
        hk_card.body().addWidget(hk_note)

        self._hk_edits: dict[str, HotkeyCaptureEdit] = {}
        rows = [
            ("panic_protect", "Panic Privacy Overlay"),
            ("recover_dismiss", "Recover / Dismiss Shield"),
            ("manual_lock", "Manual Windows Lock Shortcut"),
            ("toggle_pause", "Pause / Resume Monitoring"),
        ]
        for action_id, label in rows:
            row = QHBoxLayout()
            lbl = QLabel(label, hk_card)
            lbl.setMinimumWidth(220)
            edit = HotkeyCaptureEdit(parent=hk_card)
            edit.setAccessibleName(label)
            badge = StatusPill("PENDING", WARNING, hk_card)
            self._hk_edits[action_id] = edit
            self._hk_badges[action_id] = badge
            row.addWidget(lbl)
            row.addWidget(edit, stretch=1)
            row.addWidget(badge)
            hk_card.body().addLayout(row)

        btn_row = QHBoxLayout()
        reset_hk = QPushButton("Reset Hotkey Defaults", hk_card)
        reset_hk.setObjectName("secondaryBtn")
        reset_hk.clicked.connect(self._reset_hotkeys)
        test_lock = QPushButton("Trigger Manual Lock Now", hk_card)
        test_lock.setObjectName("dangerBtn")
        test_lock.clicked.connect(self._ctrl.lock_now)
        btn_row.addWidget(reset_hk)
        btn_row.addWidget(test_lock)
        btn_row.addStretch()
        hk_card.body().addLayout(btn_row)
        root.addWidget(hk_card)

        save_row = QHBoxLayout()
        self._status = QLabel("", body)
        self._status.setObjectName("muted")
        save_btn = QPushButton("Apply & Save Gestures / Hotkeys", body)
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._save)
        save_row.addWidget(self._status)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        root.addLayout(save_row)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)

        self._update_hk_badges(self._ctrl.hotkey_status)

    def _load_values(self) -> None:
        cfg = self._ctrl.config
        self._g_toggle.setChecked(cfg.vision.gesture.enabled)
        self._dw_slider.setValue(int(round(cfg.vision.gesture.dwell_time_s * 100)))
        self._dw_lbl.setText(f"{self._dw_slider.value() / 100:.2f}s")
        for i in range(self._sens_combo.count()):
            if self._sens_combo.itemData(i) == cfg.vision.gesture.sensitivity:
                self._sens_combo.setCurrentIndex(i)
                break
        for action_id, edit in self._hk_edits.items():
            edit.setText(getattr(cfg.hotkeys, action_id))

    def _update_hk_badges(self, status: dict[str, bool]) -> None:
        for action_id, badge in self._hk_badges.items():
            ok = status.get(action_id)
            if ok is True:
                badge.set_state("ACTIVE", SUCCESS)
            elif ok is False:
                badge.set_state("CONFLICT", DANGER)
            else:
                badge.set_state("INACTIVE", WARNING)

    def _update_gesture_preview(self, s: LiveSnapshot) -> None:
        if not self._ctrl.config.vision.gesture.enabled:
            self._g_pill.set_state("DISABLED", WARNING)
            self._g_bar.setValue(0)
            self._g_state_lbl.setText("Palm gesture trigger is currently turned off.")
            return
        pct = int(round(s.gesture_dwell * 100))
        self._g_bar.setValue(pct)
        if s.gesture == GestureType.OPEN_PALM:
            self._g_pill.set_state(f"PALM {pct}%", DANGER if pct >= 100 else WARNING)
            self._g_state_lbl.setText(f"Open palm detected (confidence {s.gesture_confidence:.0%}) — hold to trigger shield.")
        else:
            self._g_pill.set_state("READY", SUCCESS)
            self._g_state_lbl.setText("Gesture Preview: Raise an upright open palm toward webcam.")

    def _reset_hotkeys(self) -> None:
        defaults = HotkeyConfig()
        for action_id, edit in self._hk_edits.items():
            edit.setText(getattr(defaults, action_id))

    def _save(self) -> None:
        cfg = self._ctrl.config
        sens: GestureSensitivity = self._sens_combo.currentData()
        new_vision = cfg.vision.with_gesture_sensitivity(sens)
        new_vision = replace(
            new_vision,
            gesture=replace(
                new_vision.gesture,
                enabled=self._g_toggle.isChecked(),
                dwell_time_s=self._dw_slider.value() / 100.0,
            ),
        )
        new_hk = HotkeyConfig(
            panic_protect=self._hk_edits["panic_protect"].text().strip() or cfg.hotkeys.panic_protect,
            recover_dismiss=self._hk_edits["recover_dismiss"].text().strip() or cfg.hotkeys.recover_dismiss,
            manual_lock=self._hk_edits["manual_lock"].text().strip() or cfg.hotkeys.manual_lock,
            toggle_pause=self._hk_edits["toggle_pause"].text().strip() or cfg.hotkeys.toggle_pause,
        )
        self._ctrl.apply_config(replace(cfg, vision=new_vision, hotkeys=new_hk), reregister_hotkeys=True)
        self._status.setText("Gestures & global hotkeys updated.")
