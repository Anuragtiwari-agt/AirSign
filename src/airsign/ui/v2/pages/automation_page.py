"""Page 8 — Automation (5 modes, Custom Profile, Scheduling, Idle & Startup)."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.automation.profiles import AutomationProfile
from airsign.automation.scheduler import ScheduleRule
from airsign.core.enums import AutomationMode
from airsign.risk.risk_engine import RiskEngineConfigV2
from airsign.ui.v2.theme_v2 import ACCENT, TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class AutomationPageV2(QWidget):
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

        lay.addWidget(PageHeaderV2("Automation", "Operating profiles, scheduled mode switching, idle protection & custom automation."))

        # Built-in Mode Cards
        mode_card = CardV2(self, padding=16)
        self._active_mode_lbl = QLabel(f"Active Mode: {self._ctrl.automation.active_profile().name}", mode_card)
        self._active_mode_lbl.setStyleSheet(f"color: {ACCENT}; font-weight: 700; font-size: 14px;")
        mode_card.body().addWidget(self._active_mode_lbl)
        row = QHBoxLayout()
        for m, label in (
            (AutomationMode.WORK, "Work Mode"),
            (AutomationMode.STRICT, "Strict Mode"),
            (AutomationMode.MEETING, "Meeting Mode"),
            (AutomationMode.PRESENTATION, "Presentation"),
            (AutomationMode.MAXIMUM_PRIVACY, "Max Privacy"),
        ):
            b = QPushButton(label, mode_card)
            b.setObjectName("v2SecondaryBtn")
            b.clicked.connect(lambda _=False, mode=m: self._set_mode(mode))
            row.addWidget(b)
        mode_card.body().addLayout(row)
        lay.addWidget(mode_card)

        # Idle, Schedule & Startup Permissions
        perm_card = CardV2(self, padding=16)
        perms = self._ctrl.automation.permissions
        self._chk_idle = QCheckBox("Enable Idle Protection (uses Windows GetLastInputInfo)", perm_card)
        self._chk_idle.setChecked(perms.allow_idle_protection)
        self._chk_sched = QCheckBox("Enable Scheduled Mode Switching", perm_card)
        self._chk_sched.setChecked(perms.allow_schedule_switching)
        self._chk_startup = QCheckBox("Launch AirSign at Windows Sign-In (HKCU Run, opt-in)", perm_card)
        self._chk_startup.setChecked(perms.allow_startup_launch)
        for chk in (self._chk_idle, self._chk_sched, self._chk_startup):
            chk.toggled.connect(self._save_perms)
            perm_card.body().addWidget(chk)
        lay.addWidget(perm_card)

        # Schedule Rule Builder
        sc_card = CardV2(self, padding=16)
        st = QLabel("Schedule Rules", sc_card)
        st.setObjectName("v2SectionTitle")
        sc_card.body().addWidget(st)
        sr = QHBoxLayout()
        self._rule_name = QLineEdit(sc_card)
        self._rule_name.setPlaceholderText("Rule name")
        self._rule_mode = QComboBox(sc_card)
        for m in (AutomationMode.WORK, AutomationMode.STRICT, AutomationMode.MEETING, AutomationMode.MAXIMUM_PRIVACY):
            self._rule_mode.addItem(m.value, m)
        self._rule_start = QLineEdit("09:00", sc_card)
        self._rule_end = QLineEdit("17:00", sc_card)
        add_r = QPushButton("Add Rule", sc_card)
        add_r.setObjectName("v2PrimaryBtn")
        add_r.clicked.connect(self._add_rule)
        sr.addWidget(self._rule_name, stretch=2)
        sr.addWidget(self._rule_mode)
        sr.addWidget(self._rule_start)
        sr.addWidget(self._rule_end)
        sr.addWidget(add_r)
        sc_card.body().addLayout(sr)
        self._rules_list = QListWidget(sc_card)
        self._rules_list.setMaximumHeight(110)
        sc_card.body().addWidget(self._rules_list)
        lay.addWidget(sc_card)

        # Custom Profile Builder
        cp_card = CardV2(self, padding=16)
        ct = QLabel("Create Custom Profile", cp_card)
        ct.setObjectName("v2SectionTitle")
        cp_card.body().addWidget(ct)
        form = QFormLayout()
        self._cp_name = QLineEdit(cp_card)
        self._cp_name.setPlaceholderText("e.g. Library Mode")
        self._cp_mult = QDoubleSpinBox(cp_card)
        self._cp_mult.setRange(0.2, 2.0)
        self._cp_mult.setValue(1.2)
        form.addRow("Profile Name", self._cp_name)
        form.addRow("Policy Multiplier", self._cp_mult)
        cp_card.body().addLayout(form)
        save_cp = QPushButton("Save & Activate Custom Profile", cp_card)
        save_cp.setObjectName("v2PrimaryBtn")
        save_cp.clicked.connect(self._save_custom)
        cp_card.body().addWidget(save_cp)
        note = QLabel("All automated rules require explicit user permission above.", cp_card)
        note.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        cp_card.body().addWidget(note)
        lay.addWidget(cp_card)
        lay.addStretch()

        self._refresh_rules()

    def _set_mode(self, mode: AutomationMode) -> None:
        self._ctrl.set_mode(mode)
        self._active_mode_lbl.setText(f"Active Mode: {self._ctrl.automation.active_profile().name}")

    def _save_perms(self) -> None:
        cur = self._ctrl.automation.permissions
        self._ctrl.set_permissions(
            replace(
                cur,
                allow_idle_protection=self._chk_idle.isChecked(),
                allow_schedule_switching=self._chk_sched.isChecked(),
                allow_startup_launch=self._chk_startup.isChecked(),
            )
        )
        self._ctrl.set_general_prefs(startup_enabled=self._chk_startup.isChecked())

    def _add_rule(self) -> None:
        name = self._rule_name.text().strip() or "Rule"
        try:
            rule = ScheduleRule(name, self._rule_mode.currentData(), self._rule_start.text().strip(), self._rule_end.text().strip()).validate()
        except Exception:
            return
        self._ctrl.set_schedule_rules([*self._ctrl.automation.schedule_rules, rule])
        self._rule_name.clear()
        self._refresh_rules()

    def _refresh_rules(self) -> None:
        self._rules_list.clear()
        for r in self._ctrl.automation.schedule_rules:
            self._rules_list.addItem(f"{r.name}: {r.mode.value} ({r.start_hhmm} – {r.end_hhmm})")

    def _save_custom(self) -> None:
        name = self._cp_name.text().strip()
        if not name:
            return
        prof = AutomationProfile(
            mode=AutomationMode.CUSTOM,
            name=name,
            description="User-defined custom automation profile",
            policy_multiplier=self._cp_mult.value(),
            risk_config=RiskEngineConfigV2(),
        )
        self._ctrl.register_custom_profile(prof)
        self._ctrl.set_mode(AutomationMode.CUSTOM, custom_name=name)
        self._active_mode_lbl.setText(f"Active Mode: {name} (Custom)")
        self._cp_name.clear()
