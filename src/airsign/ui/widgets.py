"""Reusable polished dark glassmorphism widgets for AirSign."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from airsign.core.enums import GazeDirection
from airsign.ui.theme import (
    ACCENT,
    DANGER,
    SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
)
from airsign.windows.hotkeys import parse_hotkey_combo


class GlassCard(QFrame):
    """Rounded translucent navy surface with subtle border and soft shadow."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        object_name: str = "glassCard",
        padding: int = 18,
        shadow: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(10)

        if shadow:
            eff = QGraphicsDropShadowEffect(self)
            eff.setBlurRadius(24)
            eff.setOffset(0, 6)
            eff.setColor(QColor(0, 0, 0, 85))
            self.setGraphicsEffect(eff)

    def body(self) -> QVBoxLayout:
        return self._layout

    def set_variant(self, object_name: str) -> None:
        self.setObjectName(object_name)
        self.style().unpolish(self)
        self.style().polish(self)


class ToggleSwitch(QWidget):
    """Smooth animated Windows 11-style pill toggle switch."""

    toggled = Signal(bool)

    def __init__(self, checked: bool = False, *, large: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._checked = checked
        self._large = large
        self._knob_pos = 1.0 if checked else 0.0
        w, h = (66, 34) if large else (44, 24)
        self.setFixedSize(w, h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName("Toggle switch")

        self._anim = QPropertyAnimation(self, b"knobPos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_knob_pos(self) -> float:
        return self._knob_pos

    def _set_knob_pos(self, val: float) -> None:
        self._knob_pos = val
        self.update()

    knobPos = Property(float, _get_knob_pos, _set_knob_pos)

    def isChecked(self) -> bool:  # noqa: N802
        return self._checked

    def setChecked(self, checked: bool, *, emit_signal: bool = False) -> None:  # noqa: N802
        if self._checked == checked:
            return
        self._checked = checked
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()
        if emit_signal:
            self.toggled.emit(self._checked)

    def toggle(self) -> None:
        self.setChecked(not self._checked, emit_signal=True)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        radius = h / 2.0

        track_color = QColor(SUCCESS if self._large else ACCENT) if self._checked else QColor(52, 68, 92)
        if not self.isEnabled():
            track_color = QColor(40, 50, 66)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(track_color)
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), radius, radius)

        pad = 4.0
        knob_d = h - pad * 2
        travel = w - knob_d - pad * 2
        kx = pad + travel * self._knob_pos
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F2F6FC"))
        p.drawEllipse(QRectF(kx, pad, knob_d, knob_d))


class StatusPill(QFrame):
    """Semantic capsule pill with colored dot + concise uppercase label."""

    def __init__(self, text: str = "IDLE", color: str = TEXT_SECONDARY, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedHeight(26)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 12, 0)
        layout.setSpacing(6)
        self._dot = QLabel("●", self)
        self._label = QLabel(text, self)
        layout.addWidget(self._dot)
        layout.addWidget(self._label)
        self.set_state(text, color)

    def set_state(self, text: str, color: str) -> None:
        self._color = color
        q = QColor(color)
        self.setStyleSheet(
            f"QFrame {{ background-color: rgba({q.red()},{q.green()},{q.blue()},34); "
            f"border: 1px solid rgba({q.red()},{q.green()},{q.blue()},115); "
            f"border-radius: 13px; }}"
        )
        self._dot.setStyleSheet(f"color: {color}; font-size: 8px; background: transparent; border: none;")
        self._label.setText(text)
        self._label.setStyleSheet(
            f"color: {color}; font-size: 10px; font-weight: 700; letter-spacing: 0.6px; "
            f"background: transparent; border: none;"
        )


class MetricCard(GlassCard):
    """Compact dashboard KPI card."""

    def __init__(self, title: str, initial_value: str = "—", subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent, padding=15, shadow=True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(98)

        self._title = QLabel(title.upper(), self)
        self._title.setObjectName("metricLabel")
        self._value = QLabel(initial_value, self)
        self._value.setObjectName("metricValue")
        self._subtitle = QLabel(subtitle, self)
        self._subtitle.setObjectName("muted")

        self.body().setSpacing(4)
        self.body().addWidget(self._title)
        self.body().addWidget(self._value)
        self.body().addWidget(self._subtitle)

    def set_metric(self, value: str, subtitle: str = "", color: str = TEXT_PRIMARY) -> None:
        self._value.setText(value)
        self._value.setStyleSheet(f"font-size: 20px; font-weight: 600; color: {color};")
        self._subtitle.setText(subtitle)


class RiskArcWidget(QWidget):
    """Smooth radial arc gauge displaying live privacy risk score (0-100)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._score = 0.0
        self._label = "SAFE"
        self.setMinimumSize(156, 156)
        self.setMaximumSize(180, 180)

    def set_score(self, score: float, label: str = "") -> None:
        self._score = max(0.0, min(100.0, score))
        if label:
            self._label = label
        elif self._score >= 65:
            self._label = "CRITICAL"
        elif self._score >= 35:
            self._label = "SUSPICIOUS"
        else:
            self._label = "LOW RISK"
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 20
        rect = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)

        # Background track (240° sweep)
        track_pen = QPen(QColor(147, 164, 186, 48), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.drawArc(rect, 210 * 16, -240 * 16)

        color = DANGER if self._score >= 65 else (WARNING if self._score >= 35 else SUCCESS)
        val_pen = QPen(QColor(color), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(val_pen)
        span = int(-240 * (self._score / 100.0) * 16)
        p.drawArc(rect, 210 * 16, span)

        # Score text
        p.setPen(QColor(TEXT_PRIMARY))
        f_num = QFont("Segoe UI Variable", 24)
        f_num.setBold(True)
        p.setFont(f_num)
        p.drawText(rect.adjusted(0, -10, 0, 0), Qt.AlignmentFlag.AlignCenter, f"{int(round(self._score))}")

        p.setPen(QColor(color))
        f_lbl = QFont("Segoe UI Variable", 8)
        f_lbl.setBold(True)
        p.setFont(f_lbl)
        p.drawText(rect.adjusted(0, 44, 0, 0), Qt.AlignmentFlag.AlignCenter, self._label)


class GazeCompassWidget(QWidget):
    """Minimal directional head-pose/gaze compass visualizer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._yaw = 0.0
        self._pitch = 0.0
        self._direction = GazeDirection.UNCERTAIN
        self.setMinimumSize(130, 130)
        self.setMaximumSize(160, 160)

    def set_pose(self, yaw_deg: float | None, pitch_deg: float | None, direction: GazeDirection) -> None:
        self._yaw = 0.0 if yaw_deg is None else yaw_deg
        self._pitch = 0.0 if pitch_deg is None else pitch_deg
        self._direction = direction
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = min(self.width(), self.height()) / 2.0 - 12

        p.setPen(QPen(QColor(147, 164, 186, 60), 1.5))
        p.setBrush(QColor(11, 17, 32, 200))
        p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))

        # Inner safe zone ring
        p.setPen(QPen(QColor(54, 217, 154, 90), 1, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        ir = r * 0.52
        p.drawEllipse(QRectF(cx - ir, cy - ir, 2 * ir, 2 * ir))

        # Gaze dot projected from relative yaw/pitch (±45° max)
        dx = max(-1.0, min(1.0, self._yaw / 42.0)) * (r - 10)
        dy = -max(-1.0, min(1.0, self._pitch / 35.0)) * (r - 10)
        dot_color = (
            SUCCESS
            if self._direction == GazeDirection.LOOKING_AT_SCREEN
            else (WARNING if self._direction == GazeDirection.UNCERTAIN else DANGER)
        )
        p.setPen(QPen(QColor(dot_color), 1.5))
        p.drawLine(int(cx), int(cy), int(cx + dx), int(cy + dy))
        p.setBrush(QColor(dot_color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx + dx - 6, cy + dy - 6, 12, 12))

        if math.isfinite(dx):
            p.setPen(QColor(TEXT_SECONDARY))
            p.setFont(QFont("Segoe UI Variable", 8))
            p.drawText(QRectF(0, self.height() - 16, self.width(), 16), Qt.AlignmentFlag.AlignCenter, f"Y{self._yaw:+.0f}° P{self._pitch:+.0f}°")


class HotkeyCaptureEdit(QLineEdit):
    """Interactive key-combination capture input validating Win32 hotkey syntax."""

    hotkeyChanged = Signal(str)

    def __init__(self, initial: str = "", parent: QWidget | None = None) -> None:
        super().__init__(initial, parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Click and press hotkey combo...")
        self.setToolTip("Click here and press e.g. Ctrl+Alt+Shift+P")

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            event.accept()
            return
        if key == Qt.Key.Key_Backspace:
            return

        mods = event.modifiers()
        parts: list[str] = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("Alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("Shift")

        key_name = self._qt_key_name(key)
        if not key_name:
            return
        parts.append(key_name)
        combo = "+".join(parts)
        try:
            parse_hotkey_combo(combo)
            self.setText(combo)
            self.hotkeyChanged.emit(combo)
        except ValueError:
            pass
        event.accept()

    @staticmethod
    def _qt_key_name(key: int) -> str | None:
        if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            return chr(key)
        if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            return chr(key)
        if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F12:
            return f"F{key - Qt.Key.Key_F1 + 1}"
        special = {
            Qt.Key.Key_Space: "Space",
            Qt.Key.Key_Pause: "Pause",
            Qt.Key.Key_Home: "Home",
            Qt.Key.Key_End: "End",
            Qt.Key.Key_PageUp: "PgUp",
            Qt.Key.Key_PageDown: "PgDown",
        }
        return special.get(key)
