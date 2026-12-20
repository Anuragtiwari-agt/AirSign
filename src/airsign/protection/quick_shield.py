"""AirSign 2.0 Quick Shield — compact floating always-on-top privacy control widget."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from airsign.core.enums import RiskTier

_TIER_COLORS: dict[RiskTier, str] = {
    RiskTier.LOW: "#36D99A",
    RiskTier.ELEVATED: "#F3BD59",
    RiskTier.HIGH: "#F59E0B",
    RiskTier.CRITICAL: "#FF5D6C",
}


class QuickShieldWidget(QWidget):
    """Lightweight floating glassmorphism pill for instant shield, lock & risk readout."""

    def __init__(
        self,
        *,
        on_toggle_monitoring: Callable[[], None] | None = None,
        on_shield_now: Callable[[], None] | None = None,
        on_lock_now: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(None)
        self._on_toggle = on_toggle_monitoring
        self._on_shield = on_shield_now
        self._on_lock = on_lock_now
        self._drag_origin = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        self._build_ui()
        self.clamp_to_screen()

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        pill = QFrame(self)
        pill.setObjectName("quickShieldPill")
        pill.setStyleSheet(
            "QFrame#quickShieldPill {"
            " background-color: rgba(11, 17, 32, 232);"
            " border: 1px solid rgba(85, 200, 255, 90);"
            " border-radius: 18px;"
            "}"
        )
        lay = QHBoxLayout(pill)
        lay.setContentsMargins(12, 6, 10, 6)
        lay.setSpacing(8)

        self._risk_badge = QLabel("LOW 0", pill)
        self._risk_badge.setStyleSheet(
            "color: #36D99A; font-weight: 700; font-size: 11px; padding: 2px 8px;"
            " background: rgba(54,217,154,30); border-radius: 10px;"
        )
        lay.addWidget(self._risk_badge)

        self._toggle_btn = QPushButton("Pause", pill)
        self._toggle_btn.setStyleSheet(
            "QPushButton { background: rgba(147,164,186,32); color: #F2F6FC; border: none;"
            " border-radius: 8px; padding: 4px 10px; font-size: 11px; font-weight: 600; }"
        )
        self._toggle_btn.clicked.connect(lambda: self._on_toggle() if self._on_toggle else None)
        lay.addWidget(self._toggle_btn)

        self._shield_btn = QPushButton("Shield", pill)
        self._shield_btn.setStyleSheet(
            "QPushButton { background: #55C8FF; color: #0B1120; border: none;"
            " border-radius: 8px; padding: 4px 10px; font-size: 11px; font-weight: 700; }"
        )
        self._shield_btn.clicked.connect(lambda: self._on_shield() if self._on_shield else None)
        lay.addWidget(self._shield_btn)

        self._lock_btn = QPushButton("Lock", pill)
        self._lock_btn.setStyleSheet(
            "QPushButton { background: rgba(255,93,108,42); color: #FF5D6C;"
            " border: 1px solid rgba(255,93,108,110); border-radius: 8px;"
            " padding: 4px 10px; font-size: 11px; font-weight: 600; }"
        )
        self._lock_btn.clicked.connect(lambda: self._on_lock() if self._on_lock else None)
        lay.addWidget(self._lock_btn)

        outer.addWidget(pill)
        self.adjustSize()

    def update_status(self, *, score: float, tier: RiskTier, monitoring_active: bool) -> None:
        color = _TIER_COLORS.get(tier, "#36D99A")
        self._risk_badge.setText(f"{tier.value} {score:.0f}")
        self._risk_badge.setStyleSheet(
            f"color: {color}; font-weight: 700; font-size: 11px; padding: 2px 8px;"
            " background: rgba(148,163,184,22); border-radius: 10px;"
        )
        self._toggle_btn.setText("Pause" if monitoring_active else "Resume")

    def clamp_to_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = max(geo.left() + 8, min(self.x() if self.x() > 0 else geo.right() - self.width() - 24, geo.right() - self.width() - 8))
        y = max(geo.top() + 8, min(self.y() if self.y() > 0 else geo.bottom() - self.height() - 24, geo.bottom() - self.height() - 8))
        self.move(x, y)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None
        self.clamp_to_screen()
