"""About page — AirSign branding, live model integrity check, stack & honest limitations."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from airsign import APP_NAME, __version__
from airsign.ui.theme import ACCENT, DANGER, SUCCESS, WARNING, render_svg_pixmap, shutter_frame_svg
from airsign.ui.widgets import GlassCard, StatusPill
from airsign.vision.model_loader import list_model_status


class AboutPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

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

        hero = GlassCard(body, object_name="glassCardHighlight", padding=24)
        h_row = QHBoxLayout()
        h_row.setSpacing(18)
        logo = QLabel(hero)
        logo.setPixmap(render_svg_pixmap(shutter_frame_svg("#F2F6FC", ACCENT), 64))
        info = QVBoxLayout()
        info.setSpacing(4)
        name = QLabel(f"{APP_NAME}  v{__version__}", hero)
        name.setStyleSheet("font-size: 24px; font-weight: 700;")
        tag = QLabel("Webcam Gaze & Gesture Anti-Shoulder-Surfing Shield", hero)
        tag.setObjectName("pageSubtitle")
        badge = StatusPill("100% OFFLINE • CPU ONLY", SUCCESS, hero)
        info.addWidget(name)
        info.addWidget(tag)
        info.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)
        h_row.addWidget(logo)
        h_row.addLayout(info, stretch=1)
        hero.body().addLayout(h_row)
        root.addWidget(hero)

        # Offline Model Verification Card
        mod_card = GlassCard(body)
        mt_row = QHBoxLayout()
        mt = QLabel("Local MediaPipe Model Integrity (SHA-256)", mod_card)
        mt.setObjectName("sectionTitle")
        ref_btn = QPushButton("Re-verify Models", mod_card)
        ref_btn.setObjectName("secondaryBtn")
        ref_btn.clicked.connect(self._refresh_models)
        mt_row.addWidget(mt)
        mt_row.addStretch()
        mt_row.addWidget(ref_btn)
        mod_card.body().addLayout(mt_row)
        self._model_box = QVBoxLayout()
        self._model_box.setSpacing(8)
        mod_card.body().addLayout(self._model_box)
        root.addWidget(mod_card)

        # Honest Limitations Card
        lim_card = GlassCard(body)
        lt = QLabel("Privacy Guarantees & Known Technical Limitations", lim_card)
        lt.setObjectName("sectionTitle")
        lim_card.body().addWidget(lt)
        txt = QLabel(
            "• Zero video storage: raw webcam frames stay strictly in volatile RAM and are never recorded or uploaded.\n"
            "• Coarse head-pose gaze: standard consumer webcams cannot guarantee exact screen pixel fixation.\n"
            "• No universal third-party app control API: active windows are protected safely via AirSign's fullscreen overlay.\n"
            "• Windows Secure Desktop (UAC prompts / Lock screen) and exclusive-fullscreen games cannot be overlaid by user-mode apps.\n"
            "• RGB webcams have limited 2D spoofing resistance and narrow field-of-view coverage.",
            lim_card,
        )
        txt.setObjectName("muted")
        txt.setWordWrap(True)
        lim_card.body().addWidget(txt)
        root.addWidget(lim_card)

        root.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        self._refresh_models()

    def _refresh_models(self) -> None:
        while self._model_box.count():
            item = self._model_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        statuses = list_model_status()
        for name, st in statuses.items():
            row = QHBoxLayout()
            lbl = QLabel(name, self)
            lbl.setStyleSheet("font-size: 13px;")
            col = SUCCESS if st == "VERIFIED" else (WARNING if st == "UNVERIFIED" else DANGER)
            pill = StatusPill(st, col, self)
            row.addWidget(lbl, stretch=1)
            row.addWidget(pill)
            wrap = QWidget()
            wrap.setLayout(row)
            self._model_box.addWidget(wrap)
