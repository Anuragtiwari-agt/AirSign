"""Reusable AirSign 2.0 widgets: Card, KPI Tile, Risk Gauge, Privacy Radar & Live Chart."""

from __future__ import annotations

import math
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from airsign.core.enums import ObserverViewingLikelihood, RiskTier
from airsign.ui.v2.theme_v2 import (
    ACCENT,
    DANGER,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
)

__all__ = [
    "CardV2",
    "KpiTileV2",
    "PageHeaderV2",
    "PrivacyRadarWidget",
    "RiskGaugeWidget",
    "RollingLineChart",
]


def tier_color(tier: RiskTier) -> str:
    if tier == RiskTier.CRITICAL:
        return DANGER
    if tier == RiskTier.HIGH:
        return "#F59E0B"
    if tier == RiskTier.ELEVATED:
        return WARNING
    return SUCCESS


class CardV2(QFrame):
    """Consistent rounded glassmorphism card."""

    def __init__(self, parent: QWidget | None = None, *, variant: str = "v2Card", padding: int = 16) -> None:
        super().__init__(parent)
        self.setObjectName(variant)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(padding, padding, padding, padding)
        self._lay.setSpacing(10)

    def body(self) -> QVBoxLayout:
        return self._lay

    def set_variant(self, variant: str) -> None:
        self.setObjectName(variant)
        self.style().unpolish(self)
        self.style().polish(self)


class PageHeaderV2(QWidget):
    """Consistent top header bar inside each page."""

    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 4)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        t = QLabel(title, self)
        t.setObjectName("v2PageTitle")
        s = QLabel(subtitle, self)
        s.setObjectName("v2PageSub")
        s.setWordWrap(True)
        text_col.addWidget(t)
        text_col.addWidget(s)
        lay.addLayout(text_col, stretch=1)
        self._actions_lay = QHBoxLayout()
        self._actions_lay.setSpacing(8)
        lay.addLayout(self._actions_lay)

    def actions(self) -> QHBoxLayout:
        return self._actions_lay


class KpiTileV2(CardV2):
    """Compact metric card with label, tabular value, and subtle sub-label."""

    def __init__(self, label: str, initial: str = "—", sub: str = "", accent: str = TEXT_PRIMARY, parent: QWidget | None = None) -> None:
        super().__init__(parent, padding=14)
        lbl = QLabel(label.upper(), self)
        lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: 700; letter-spacing: 0.9px;")
        self._val = QLabel(initial, self)
        f = QFont("Segoe UI Variable", 19)
        f.setBold(True)
        self._val.setFont(f)
        self._val.setStyleSheet(f"color: {accent};")
        self._sub = QLabel(sub, self)
        self._sub.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        self._sub.setWordWrap(True)
        self.body().addWidget(lbl)
        self.body().addWidget(self._val)
        self.body().addWidget(self._sub)
        self.body().setSpacing(3)

    def set_value(self, value: str, sub: str = "", color: str = TEXT_PRIMARY) -> None:
        self._val.setText(value)
        self._val.setStyleSheet(f"color: {color};")
        self._sub.setText(sub)


class RiskGaugeWidget(QWidget):
    """Semicircular heuristic risk index gauge (0-100)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._score = 0.0
        self._tier = RiskTier.LOW
        self._label = "MONITORING"
        self.setMinimumSize(190, 128)

    def set_risk(self, score: float, tier: RiskTier, label: str = "") -> None:
        self._score = max(0.0, min(100.0, score))
        self._tier = tier
        self._label = label or tier.value
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        size = min(w - 24, h * 1.55)
        rect = QRectF((w - size) / 2.0, 12.0, size, size)

        # Track arc
        track_pen = QPen(QColor(147, 164, 186, 48), 12, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.drawArc(rect, 0 * 16, 180 * 16)

        # Active arc
        col = QColor(tier_color(self._tier))
        val_pen = QPen(col, 12, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(val_pen)
        span = -int(round((self._score / 100.0) * 180.0 * 16))
        p.drawArc(rect, 180 * 16, span)

        # Numeric score
        p.setPen(QColor(TEXT_PRIMARY))
        nf = QFont("Segoe UI Variable", 28)
        nf.setBold(True)
        p.setFont(nf)
        p.drawText(QRectF(0, 34, w, 46), Qt.AlignmentFlag.AlignCenter, f"{self._score:.0f}")

        # Tier label
        p.setPen(col)
        tf = QFont("Segoe UI Variable", 9)
        tf.setBold(True)
        p.setFont(tf)
        p.drawText(QRectF(0, 80, w, 24), Qt.AlignmentFlag.AlignCenter, self._label)

        # Honest disclaimer caption
        p.setPen(QColor(TEXT_MUTED))
        p.setFont(QFont("Segoe UI Variable", 8))
        p.drawText(QRectF(0, h - 22, w, 18), Qt.AlignmentFlag.AlignCenter, "Heuristic Risk Index (0–100)")


class PrivacyRadarWidget(QWidget):
    """Animated camera-relative radar displaying primary anchor & potential observer blips."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sweep_deg = 0.0
        self._primary_pos: tuple[float, float] | None = None
        self._observers: list[tuple[int, float, float, float, ObserverViewingLikelihood]] = []
        self._active = False
        self.setMinimumSize(320, 320)

        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._tick)

    def start_animation(self) -> None:
        self._active = True
        if not self._timer.isActive():
            self._timer.start()

    def stop_animation(self) -> None:
        self._active = False
        self._timer.stop()

    def update_tracks(
        self,
        *,
        primary_pos: tuple[float, float] | None,
        observers: list[tuple[int, float, float, float, ObserverViewingLikelihood]],
        active: bool,
    ) -> None:
        self._primary_pos = primary_pos
        self._observers = observers
        self._active = active
        if active and not self._timer.isActive():
            self._timer.start()
        elif not active and self._timer.isActive():
            self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._sweep_deg = (self._sweep_deg + 3.2) % 360.0
        self.update()

    def _map_to_radar(self, nx: float, ny: float, cx: float, cy: float, r: float) -> QPointF:
        """Map normalized camera frame [0..1] into camera-relative polar plot."""
        dx = (nx - 0.5) * 1.75
        dy = (ny - 0.5) * 1.75
        dist = math.hypot(dx, dy)
        if dist > 0.90:
            scale = 0.90 / dist
            dx *= scale
            dy *= scale
        return QPointF(cx + dx * r, cy + dy * r)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, (h - 24.0) / 2.0
        r = max(40.0, min(w, h - 32.0) * 0.44)

        # Base circle
        p.setPen(QPen(QColor(85, 200, 255, 72), 1.5))
        p.setBrush(QColor(11, 17, 32, 230))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Concentric range rings
        p.setPen(QPen(QColor(147, 164, 186, 40), 1, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for frac in (0.33, 0.66):
            p.drawEllipse(QPointF(cx, cy), r * frac, r * frac)

        # Crosshair
        p.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
        p.drawLine(QPointF(cx, cy - r), QPointF(cx, cy + r))

        # Approximate ~70° camera FOV cone pointing "up"
        fov_rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        p.setPen(QPen(QColor(85, 200, 255, 55), 1))
        p.setBrush(QColor(85, 200, 255, 16))
        p.drawPie(fov_rect, 55 * 16, 70 * 16)

        # Animated sweep cone
        if self._active:
            grad = QConicalGradient(QPointF(cx, cy), self._sweep_deg)
            grad.setColorAt(0.0, QColor(85, 200, 255, 85))
            grad.setColorAt(0.14, QColor(85, 200, 255, 0))
            grad.setColorAt(1.0, QColor(85, 200, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawEllipse(QPointF(cx, cy), r, r)

        # Primary user blip
        if self._primary_pos is not None:
            pt = self._map_to_radar(self._primary_pos[0], self._primary_pos[1], cx, cy, r)
            p.setPen(QPen(QColor(SUCCESS), 2))
            p.setBrush(QColor(54, 217, 154, 180))
            p.drawEllipse(pt, 9, 9)
            p.setPen(QColor(TEXT_PRIMARY))
            p.setFont(QFont("Segoe UI Variable", 8, QFont.Weight.Bold))
            p.drawText(QRectF(pt.x() - 36, pt.y() + 10, 72, 16), Qt.AlignmentFlag.AlignCenter, "PRIMARY")

        # Secondary potential observer blips
        for tid, nx, ny, conf, likelihood in self._observers:
            pt = self._map_to_radar(nx, ny, cx, cy, r)
            col = QColor(DANGER if likelihood == ObserverViewingLikelihood.ELEVATED else WARNING)
            ring_r = 9 + int(conf * 10)
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 110), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(pt, ring_r, ring_r)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(pt, 7, 7)
            p.setPen(QColor(TEXT_PRIMARY))
            p.setFont(QFont("Segoe UI Variable", 8, QFont.Weight.Bold))
            p.drawText(QRectF(pt.x() - 40, pt.y() + 11, 80, 16), Qt.AlignmentFlag.AlignCenter, f"ID#{tid} {conf:.0%}")

        # Honest label
        p.setPen(QColor(TEXT_MUTED))
        p.setFont(QFont("Segoe UI Variable", 8))
        p.drawText(
            QRectF(4, h - 22, w - 8, 20),
            Qt.AlignmentFlag.AlignCenter,
            "Camera-Relative Visualization (~70° FOV) — not proof of screen reading",
        )


class RollingLineChart(QWidget):
    """Real-time rolling line chart for CPU, RAM, Latency, or FPS telemetry."""

    def __init__(self, title: str, unit: str, color: str = ACCENT, max_points: int = 90, min_max_y: float = 10.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._unit = unit
        self._color = QColor(color)
        self._values: deque[float] = deque(maxlen=max_points)
        self._min_max_y = min_max_y
        self.setMinimumHeight(145)

    def push_value(self, val: float) -> None:
        self._values.append(max(0.0, float(val)))
        self.update()

    def clear(self) -> None:
        self._values.clear()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor(147, 164, 186, 36), 1))
        p.setBrush(QColor(11, 17, 32, 180))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)

        cur_txt = f"{self._values[-1]:.1f} {self._unit}" if self._values else "Waiting for data..."
        p.setPen(QColor(TEXT_SECONDARY))
        p.setFont(QFont("Segoe UI Variable", 9, QFont.Weight.DemiBold))
        p.drawText(QRectF(12, 8, w * 0.6, 20), Qt.AlignmentFlag.AlignLeft, self._title)

        p.setPen(self._color)
        p.setFont(QFont("Segoe UI Variable", 10, QFont.Weight.Bold))
        p.drawText(QRectF(w * 0.4, 8, w * 0.6 - 12, 20), Qt.AlignmentFlag.AlignRight, cur_txt)

        pad_l, pad_r, pad_t, pad_b = 12.0, 12.0, 34.0, 14.0
        cw = max(10.0, w - pad_l - pad_r)
        ch = max(10.0, h - pad_t - pad_b)

        # Horizontal grid lines
        p.setPen(QPen(QColor(147, 164, 186, 24), 1))
        for i in range(3):
            gy = pad_t + ch * (i / 2.0)
            p.drawLine(QPointF(pad_l, gy), QPointF(pad_l + cw, gy))

        if len(self._values) < 2:
            p.setPen(QColor(TEXT_MUTED))
            p.setFont(QFont("Segoe UI Variable", 9))
            p.drawText(QRectF(0, pad_t, w, ch), Qt.AlignmentFlag.AlignCenter, "Collecting live telemetry...")
            return

        y_max = max(self._min_max_y, max(self._values) * 1.15)
        n = len(self._values)
        path = QPainterPath()
        fill = QPainterPath()
        for idx, v in enumerate(self._values):
            x = pad_l + cw * (idx / max(n - 1, 1))
            y = pad_t + ch * (1.0 - min(1.0, v / y_max))
            if idx == 0:
                path.moveTo(x, y)
                fill.moveTo(x, pad_t + ch)
                fill.lineTo(x, y)
            else:
                path.lineTo(x, y)
                fill.lineTo(x, y)
        fill.lineTo(pad_l + cw, pad_t + ch)
        fill.closeSubpath()

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._color.red(), self._color.green(), self._color.blue(), 42))
        p.drawPath(fill)
        p.setPen(QPen(self._color, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
