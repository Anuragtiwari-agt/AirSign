"""Page 13 — About AirSign 2.0 (brand lockup, version, verified model hashes & limitations)."""

from __future__ import annotations

import json

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.paths import get_models_dir
from airsign.protection.overlay_v2 import SECURE_DESKTOP_LIMITATIONS
from airsign.ui.v2.theme_v2 import (
    ACCENT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    render_svg_pixmap,
    shutter_frame_svg,
)
from airsign.ui.v2.widgets_v2 import CardV2, PageHeaderV2


class AboutPageV2(QWidget):
    def __init__(self, ctrl: AirSignV2Controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(PageHeaderV2("About AirSign 2.0", "Offline, CPU-only AI webcam privacy & anti-shoulder-surfing shield."))

        brand_card = CardV2(self, padding=20)
        row = QHBoxLayout()
        icon_lbl = QLabel(brand_card)
        icon_lbl.setPixmap(render_svg_pixmap(shutter_frame_svg(), 64))
        info = QVBoxLayout()
        name = QLabel("AirSign v2.0.0 — Shutter Frame Edition", brand_card)
        name.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {TEXT_PRIMARY};")
        tag = QLabel("Built with Python, OpenCV, MediaPipe Tasks (CPU), NumPy, PySide6, SQLite & Win32 APIs.", brand_card)
        tag.setStyleSheet(f"color: {ACCENT}; font-size: 13px;")
        info.addWidget(name)
        info.addWidget(tag)
        row.addWidget(icon_lbl)
        row.addLayout(info, stretch=1)
        brand_card.body().addLayout(row)
        lay.addWidget(brand_card)

        # Verified model checksums
        mod_card = CardV2(self, padding=16)
        mt = QLabel("Local MediaPipe Models (SHA-256)", mod_card)
        mt.setObjectName("v2SectionTitle")
        mod_card.body().addWidget(mt)
        cs_path = get_models_dir() / "checksums.json"
        if cs_path.exists():
            data = json.loads(cs_path.read_text(encoding="utf-8"))
            lines: list[str] = []
            for k, v in data.items():
                if isinstance(v, dict):
                    sha = str(v.get("sha256", ""))[:20]
                    mb = float(v.get("size_bytes", 0)) / (1024 * 1024)
                    lines.append(f"• {k} ({mb:.2f} MB) — sha256: {sha}…")
                else:
                    lines.append(f"• {k}: {str(v)[:20]}…")
            text = "\n".join(lines)
        else:
            text = "Model checksum manifest not found."
        ml = QLabel(text, mod_card)
        ml.setStyleSheet(f"color: {TEXT_SECONDARY}; font-family: 'Cascadia Mono', monospace; font-size: 12px;")
        ml.setWordWrap(True)
        mod_card.body().addWidget(ml)
        lay.addWidget(mod_card)

        lim_card = CardV2(self, padding=16)
        lt = QLabel("Platform & Detection Honesty Disclosure", lim_card)
        lt.setObjectName("v2SectionTitle")
        lim_card.body().addWidget(lt)
        lb = QLabel(
            "• Secondary face detection indicates a *potential observer*, not proof of reading your screen.\n"
            "• Webcam gaze estimates are coarse head-pose + iris approximations, not eye-tracker pixel fixation.\n"
            + "\n".join(f"• {s}" for s in SECURE_DESKTOP_LIMITATIONS),
            lim_card,
        )
        lb.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        lb.setWordWrap(True)
        lim_card.body().addWidget(lb)
        lay.addWidget(lim_card)
        lay.addStretch()
