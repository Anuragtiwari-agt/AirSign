"""Page 3 — Animated Camera-Relative Privacy Radar."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from airsign.app.v2_controller import AirSignV2Controller
from airsign.ui.v2.theme_v2 import TEXT_SECONDARY
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2, PrivacyRadarWidget


class PrivacyRadarPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(
            PageHeaderV2(
                "Privacy Radar",
                "Camera-relative visualization (~70° FOV) showing primary anchor, potential observers & Entry/Exit events.",
            )
        )

        row = QHBoxLayout()
        row.setSpacing(16)

        radar_card = CardV2(self, padding=14)
        self._radar = PrivacyRadarWidget(radar_card)
        radar_card.body().addWidget(self._radar, stretch=1)
        row.addWidget(radar_card, stretch=2)

        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        tracks_card = CardV2(self, padding=14)
        t_hdr = QLabel("Active Faces & Risk Contributors", tracks_card)
        t_hdr.setObjectName("v2SectionTitle")
        tracks_card.body().addWidget(t_hdr)
        self._risk_bar = QProgressBar(tracks_card)
        self._risk_bar.setRange(0, 100)
        self._risk_bar.setFormat("Risk Index: %v / 100")
        tracks_card.body().addWidget(self._risk_bar)
        self._contrib_lbl = QLabel("No active threat contributors.", tracks_card)
        self._contrib_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        self._contrib_lbl.setWordWrap(True)
        tracks_card.body().addWidget(self._contrib_lbl)
        right_col.addWidget(tracks_card)

        ev_card = CardV2(self, padding=14)
        e_hdr = QLabel("Recent Face Entry / Exit Events", ev_card)
        e_hdr.setObjectName("v2SectionTitle")
        ev_card.body().addWidget(e_hdr)
        self._ev_list = QListWidget(ev_card)
        self._ev_list.setStyleSheet("background: rgba(11,17,32,160); border-radius: 8px; border: none;")
        ev_card.body().addWidget(self._ev_list, stretch=1)
        right_col.addWidget(ev_card, stretch=1)

        row.addLayout(right_col, stretch=1)
        lay.addLayout(row, stretch=1)

        self._ctrl.telemetry_updated.connect(self._on_telemetry)

    def _on_telemetry(self, d: dict) -> None:
        pt = d["primary_track"]
        prim_pos = (pt.box.cx, pt.box.cy) if pt is not None else None
        obs_by_id = {o.track_id: o.likelihood for o in d["observers"]}
        blips = [
            (s.track_id, s.box.cx, s.box.cy, s.confidence, obs_by_id.get(s.track_id))
            for s in d["secondary_tracks"]
            if obs_by_id.get(s.track_id) is not None
        ]
        self._radar.update_tracks(
            primary_pos=prim_pos,
            observers=blips,
            active=bool(d["monitoring_active"] and not d["paused"]),
        )
        self._risk_bar.setValue(int(round(float(d["risk_score"]))))
        contribs = d["contributors"]
        if contribs:
            self._contrib_lbl.setText("\n".join(f"• {c.signal}: +{c.points:.1f} ({c.note})" for c in contribs))
        else:
            self._contrib_lbl.setText("No active threat contributors.")

        self._ev_list.clear()
        for ev in list(d["face_events"])[:12]:
            role = "PRIMARY" if ev.is_primary else "VISITOR"
            self._ev_list.addItem(f"[{ev.kind.value}] ID#{ev.track_id} ({role}) conf={ev.confidence:.2f} dur={ev.duration_s:.1f}s")
