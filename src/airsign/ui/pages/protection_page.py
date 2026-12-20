"""Protection Settings page — overlay, dimming, explicit OS lock opt-in, app lists, recovery & hotkey."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from airsign.app.controller import AirSignController
from airsign.core.enums import AppPolicyMode, OverlayStyle
from airsign.ui.widgets import GlassCard, HotkeyCaptureEdit, ToggleSwitch


class ProtectionPage(QWidget):
    def __init__(self, controller: AirSignController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_values()
        self._ctrl.configChanged.connect(lambda _c: self._load_values())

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

        t = QLabel("Protection Settings", body)
        t.setObjectName("pageTitle")
        s = QLabel("Configure overlays, screen dimming, Windows lock safety, and app policies", body)
        s.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(s)

        # Visual Protection card
        vis_card = GlassCard(body)
        vis_title = QLabel("Overlay & Screen Dimming", vis_card)
        vis_title.setObjectName("sectionTitle")
        vis_card.body().addWidget(vis_title)

        ov_row = QHBoxLayout()
        ov_row.addWidget(QLabel("Fullscreen Privacy Overlay", vis_card))
        ov_row.addStretch()
        self._ov_toggle = ToggleSwitch(parent=vis_card)
        ov_row.addWidget(self._ov_toggle)
        vis_card.body().addLayout(ov_row)

        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Overlay Appearance", vis_card))
        self._style_combo = QComboBox(vis_card)
        self._style_combo.addItem("Frosted Navy Shield", OverlayStyle.FROSTED_NAVY)
        self._style_combo.addItem("Minimal Dark Shield", OverlayStyle.MINIMAL_SHIELD)
        self._style_combo.addItem("Opaque Black", OverlayStyle.OPAQUE_BLACK)
        style_row.addWidget(self._style_combo, stretch=1)
        vis_card.body().addLayout(style_row)

        self._show_reason_cb = QCheckBox("Display threat reason text on overlay (uncheck for discretion)", vis_card)
        vis_card.body().addWidget(self._show_reason_cb)

        dim_row = QHBoxLayout()
        dim_row.addWidget(QLabel("Screen Dimming (Overlay-based)", vis_card))
        dim_row.addStretch()
        self._dim_toggle = ToggleSwitch(parent=vis_card)
        dim_row.addWidget(self._dim_toggle)
        vis_card.body().addLayout(dim_row)

        op_row = QHBoxLayout()
        op_row.addWidget(QLabel("Dimming Opacity", vis_card))
        self._op_slider = QSlider(Qt.Orientation.Horizontal, vis_card)
        self._op_slider.setRange(20, 95)
        self._op_lbl = QLabel("78%", vis_card)
        self._op_lbl.setStyleSheet("color: #55C8FF; font-weight: 600;")
        self._op_slider.valueChanged.connect(lambda v: self._op_lbl.setText(f"{v}%"))
        op_row.addWidget(self._op_slider, stretch=1)
        op_row.addWidget(self._op_lbl)
        vis_card.body().addLayout(op_row)
        root.addWidget(vis_card)

        # Windows Lock & Recovery card
        lk_card = GlassCard(body)
        lk_title = QLabel("Windows Lock & Recovery Safety", lk_card)
        lk_title.setObjectName("sectionTitle")
        lk_card.body().addWidget(lk_title)

        self._auto_lock_cb = QCheckBox("Allow automatic Windows workstation locking (explicit opt-in)", lk_card)
        self._auto_lock_cb.setStyleSheet("color: #F3BD59;")
        lk_card.body().addWidget(self._auto_lock_cb)

        al_row = QHBoxLayout()
        al_row.addWidget(QLabel("Auto-lock delay after active threat", lk_card))
        self._al_slider = QSlider(Qt.Orientation.Horizontal, lk_card)
        self._al_slider.setRange(5, 120)
        self._al_lbl = QLabel("30s", lk_card)
        self._al_slider.valueChanged.connect(lambda v: self._al_lbl.setText(f"{v}s"))
        al_row.addWidget(self._al_slider, stretch=1)
        al_row.addWidget(self._al_lbl)
        lk_card.body().addLayout(al_row)

        rec_row = QHBoxLayout()
        rec_row.addWidget(QLabel("Recovery hold delay (safe duration)", lk_card))
        self._rec_slider = QSlider(Qt.Orientation.Horizontal, lk_card)
        self._rec_slider.setRange(5, 80)
        self._rec_lbl = QLabel("1.5s", lk_card)
        self._rec_slider.valueChanged.connect(lambda v: self._rec_lbl.setText(f"{v / 10:.1f}s"))
        rec_row.addWidget(self._rec_slider, stretch=1)
        rec_row.addWidget(self._rec_lbl)
        lk_card.body().addLayout(rec_row)

        hk_row = QHBoxLayout()
        hk_row.addWidget(QLabel("Emergency Protection Hotkey", lk_card))
        self._panic_hk = HotkeyCaptureEdit(parent=lk_card)
        hk_row.addWidget(self._panic_hk, stretch=1)
        lk_card.body().addLayout(hk_row)
        root.addWidget(lk_card)

        # Protected Apps Policy card
        app_card = GlassCard(body)
        app_title = QLabel("Application Protection Policy", app_card)
        app_title.setObjectName("sectionTitle")
        app_card.body().addWidget(app_title)

        note = QLabel(
            "Note: Windows has no universal API to blur/pause arbitrary third-party apps. "
            "AirSign protects active apps safely via its global fullscreen privacy overlay.",
            app_card,
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        app_card.body().addWidget(note)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Policy Mode", app_card))
        self._mode_combo = QComboBox(app_card)
        self._mode_combo.addItem("Always Protect", AppPolicyMode.ALWAYS)
        self._mode_combo.addItem("Only Protected Apps (Strict list)", AppPolicyMode.ONLY_PROTECTED_APPS)
        self._mode_combo.addItem("Pause on Excluded Apps", AppPolicyMode.PAUSE_ON_EXCLUDED_APPS)
        mode_row.addWidget(self._mode_combo, stretch=1)
        app_card.body().addLayout(mode_row)

        lists_row = QHBoxLayout()
        # Protected list
        p_col = QVBoxLayout()
        p_col.addWidget(QLabel("Protected / Strict Apps (.exe)", app_card))
        self._prot_list = QListWidget(app_card)
        self._prot_list.setMaximumHeight(110)
        self._prot_in = QLineEdit(app_card)
        self._prot_in.setPlaceholderText("e.g. keepassxc.exe")
        p_btns = QHBoxLayout()
        p_add = QPushButton("Add", app_card)
        p_add.setObjectName("secondaryBtn")
        p_add.clicked.connect(lambda: self._add_item(self._prot_in, self._prot_list))
        p_rem = QPushButton("Remove", app_card)
        p_rem.setObjectName("secondaryBtn")
        p_rem.clicked.connect(lambda: self._rem_item(self._prot_list))
        p_btns.addWidget(self._prot_in, stretch=1)
        p_btns.addWidget(p_add)
        p_btns.addWidget(p_rem)
        p_col.addWidget(self._prot_list)
        p_col.addLayout(p_btns)

        # Excluded list
        e_col = QVBoxLayout()
        e_col.addWidget(QLabel("Excluded Apps (e.g. video calls)", app_card))
        self._excl_list = QListWidget(app_card)
        self._excl_list.setMaximumHeight(110)
        self._excl_in = QLineEdit(app_card)
        self._excl_in.setPlaceholderText("e.g. zoom.exe")
        e_btns = QHBoxLayout()
        e_add = QPushButton("Add", app_card)
        e_add.setObjectName("secondaryBtn")
        e_add.clicked.connect(lambda: self._add_item(self._excl_in, self._excl_list))
        e_rem = QPushButton("Remove", app_card)
        e_rem.setObjectName("secondaryBtn")
        e_rem.clicked.connect(lambda: self._rem_item(self._excl_list))
        e_btns.addWidget(self._excl_in, stretch=1)
        e_btns.addWidget(e_add)
        e_btns.addWidget(e_rem)
        e_col.addWidget(self._excl_list)
        e_col.addLayout(e_btns)

        lists_row.addLayout(p_col)
        lists_row.addLayout(e_col)
        app_card.body().addLayout(lists_row)
        root.addWidget(app_card)

        save_row = QHBoxLayout()
        self._status = QLabel("", body)
        self._status.setObjectName("muted")
        save_btn = QPushButton("Apply & Save Protection Settings", body)
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._save)
        save_row.addWidget(self._status)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        root.addLayout(save_row)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)

    @staticmethod
    def _add_item(edit: QLineEdit, lw: QListWidget) -> None:
        val = edit.text().strip().lower()
        if not val:
            return
        if not val.endswith(".exe"):
            val += ".exe"
        existing = {lw.item(i).text().lower() for i in range(lw.count())}
        if val not in existing:
            lw.addItem(val)
        edit.clear()

    @staticmethod
    def _rem_item(lw: QListWidget) -> None:
        for item in lw.selectedItems():
            lw.takeItem(lw.row(item))

    def _load_values(self) -> None:
        cfg = self._ctrl.config
        self._ov_toggle.setChecked(cfg.general.overlay_enabled)
        self._dim_toggle.setChecked(cfg.general.dimming_enabled)
        self._show_reason_cb.setChecked(cfg.overlay.show_reason)
        self._op_slider.setValue(int(round(cfg.dim.active_opacity * 100)))
        self._op_lbl.setText(f"{self._op_slider.value()}%")
        self._auto_lock_cb.setChecked(cfg.privacy.allow_auto_os_lock)
        self._al_slider.setValue(int(round(cfg.privacy.auto_lock_after_s)))
        self._al_lbl.setText(f"{self._al_slider.value()}s")
        self._rec_slider.setValue(int(round(cfg.privacy.recovery_hold_s * 10)))
        self._rec_lbl.setText(f"{self._rec_slider.value() / 10:.1f}s")
        self._panic_hk.setText(cfg.hotkeys.panic_protect)

        for i in range(self._style_combo.count()):
            if self._style_combo.itemData(i) == cfg.overlay.style:
                self._style_combo.setCurrentIndex(i)
                break
        for i in range(self._mode_combo.count()):
            if self._mode_combo.itemData(i) == cfg.window_policy.mode:
                self._mode_combo.setCurrentIndex(i)
                break

        self._prot_list.clear()
        self._prot_list.addItems(cfg.window_policy.protected_apps)
        self._excl_list.clear()
        self._excl_list.addItems(cfg.window_policy.excluded_apps)

    def _save(self) -> None:
        cfg = self._ctrl.config
        prot = tuple(self._prot_list.item(i).text().lower() for i in range(self._prot_list.count()))
        excl = tuple(self._excl_list.item(i).text().lower() for i in range(self._excl_list.count()))

        new_cfg = replace(
            cfg,
            general=replace(
                cfg.general,
                overlay_enabled=self._ov_toggle.isChecked(),
                dimming_enabled=self._dim_toggle.isChecked(),
            ),
            overlay=replace(
                cfg.overlay,
                style=self._style_combo.currentData(),
                show_reason=self._show_reason_cb.isChecked(),
            ),
            dim=replace(cfg.dim, active_opacity=self._op_slider.value() / 100.0),
            privacy=replace(
                cfg.privacy,
                allow_auto_os_lock=self._auto_lock_cb.isChecked(),
                auto_lock_after_s=float(self._al_slider.value()),
                recovery_hold_s=self._rec_slider.value() / 10.0,
            ),
            window_policy=replace(
                cfg.window_policy,
                mode=self._mode_combo.currentData(),
                protected_apps=prot,
                excluded_apps=excl,
            ),
            hotkeys=replace(cfg.hotkeys, panic_protect=self._panic_hk.text().strip() or cfg.hotkeys.panic_protect),
        )
        self._ctrl.apply_config(new_cfg)
        self._status.setText("Protection settings saved & applied.")
