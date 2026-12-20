"""Centralized dark glassmorphism design tokens, QSS stylesheet, and SVG icon helpers."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from airsign.core.paths import get_app_root

# Exact Phase 4 Visual Identity Tokens
BG_PRIMARY = "#0B1120"
BG_SECONDARY = "#111C2E"
GLASS_SURFACE = "rgba(17, 28, 46, 188)"
GLASS_HOVER = "rgba(25, 40, 65, 210)"
GLASS_BORDER = "rgba(147, 164, 186, 40)"
ACCENT = "#55C8FF"
ACCENT_SOFT = "rgba(85, 200, 255, 32)"
SUCCESS = "#36D99A"
SUCCESS_SOFT = "rgba(54, 217, 154, 34)"
WARNING = "#F3BD59"
WARNING_SOFT = "rgba(243, 189, 89, 34)"
DANGER = "#FF5D6C"
DANGER_SOFT = "rgba(255, 93, 108, 36)"
TEXT_PRIMARY = "#F2F6FC"
TEXT_SECONDARY = "#93A4BA"
TEXT_MUTED = "#667A94"

# AirSign Production Brand Mark — "Shutter Frame" (Concept B approved)
_SHUTTER_BRACKET_D = (
    "M 76 28 H 184 A 14 14 0 0 1 184 56 H 76 "
    "A 20 20 0 0 0 56 76 V 184 A 14 14 0 0 1 28 184 V 76 "
    "A 48 48 0 0 1 76 28 Z"
)
_SHUTTER_PANE_D = (
    "M 228 107.8 V 180 A 48 48 0 0 1 180 228 H 107.8 "
    "A 14 14 0 0 1 97.9 204.1 L 204.1 97.9 "
    "A 14 14 0 0 1 228 107.8 Z"
)
_SHUTTER_IRIS_D = "M 112 86 A 26 26 0 1 1 112 138 A 26 26 0 1 1 112 86 Z"


def shutter_frame_svg(
    bracket_color: str = "#F2F6FC",
    accent_color: str = ACCENT,
) -> str:
    """Render the official AirSign Shutter Frame SVG with dynamic accent/status color."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
        f'<path fill="{bracket_color}" d="{_SHUTTER_BRACKET_D}"/>'
        f'<path fill="{accent_color}" d="{_SHUTTER_PANE_D}"/>'
        f'<path fill="{accent_color}" d="{_SHUTTER_IRIS_D}"/>'
        "</svg>"
    )


def _tray_badge_svg(accent_color: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
        '<rect x="6" y="6" width="244" height="244" rx="54" fill="#0B1120" stroke="#243A59" stroke-width="8"/>'
        '<g transform="translate(36, 36) scale(0.71875)">'
        f'<path fill="#F2F6FC" d="{_SHUTTER_BRACKET_D}"/>'
        f'<path fill="{accent_color}" d="{_SHUTTER_PANE_D}"/>'
        f'<path fill="{accent_color}" d="{_SHUTTER_IRIS_D}"/>'
        "</g></svg>"
    )


# Minimal monochrome SVG icons for navigation & top bar
_ICON_PATHS: dict[str, str] = {
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "live": '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2.5"/>',
    "detection": '<circle cx="12" cy="12" r="3.2"/><path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7z"/>',
    "protection": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "gestures": '<path d="M18 11V6a2 2 0 0 0-4 0v4M14 10V4a2 2 0 0 0-4 0v6M10 10.5V6a2 2 0 0 0-4 0v8l-1.5-1.5a2 2 0 0 0-2.8 2.8l5 5A6 6 0 0 0 11 22h2a6 6 0 0 0 6-6v-5a2 2 0 0 0-1-0Z"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "about": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "camera": '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
    "minimize": '<line x1="5" y1="12" x2="19" y2="12"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "close": '<line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/>',
}


def render_svg_pixmap(svg: str, size: int = 24) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return pm


def make_icon(name: str, color: str = TEXT_SECONDARY, size: int = 20) -> QIcon:
    body = _ICON_PATHS.get(name, _ICON_PATHS["overview"])
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    return QIcon(render_svg_pixmap(svg, size))


def make_brand_icon(accent_color: str = ACCENT, size: int = 64) -> QIcon:
    ico_path = get_app_root() / "assets" / "brand" / "airsign.ico"
    if accent_color == ACCENT and ico_path.exists():
        return QIcon(str(ico_path))
    return QIcon(render_svg_pixmap(_tray_badge_svg(accent_color), size))


def make_tray_icon(dot_color: str = SUCCESS, size: int = 64) -> QIcon:
    return QIcon(render_svg_pixmap(_tray_badge_svg(dot_color), size))


def build_stylesheet() -> str:
    return f"""
    * {{
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
        color: {TEXT_PRIMARY};
    }}
    QLabel {{
        background: transparent;
        border: none;
    }}
    QCheckBox {{
        background: transparent;
        border: none;
        spacing: 8px;
        font-size: 13px;
        color: {TEXT_PRIMARY};
    }}
    QMainWindow, QWidget#rootWindow {{
        background-color: {BG_PRIMARY};
    }}
    QWidget#topBar {{
        background-color: rgba(11, 17, 32, 235);
        border-bottom: 1px solid {GLASS_BORDER};
    }}
    QWidget#sidebar {{
        background-color: rgba(17, 28, 46, 225);
        border-right: 1px solid {GLASS_BORDER};
    }}
    QFrame#glassCard {{
        background-color: {GLASS_SURFACE};
        border: 1px solid {GLASS_BORDER};
        border-radius: 14px;
    }}
    QFrame#glassCardHighlight {{
        background-color: rgba(17, 28, 46, 212);
        border: 1px solid rgba(85, 200, 255, 90);
        border-radius: 14px;
    }}
    QFrame#glassCardSafe {{
        background-color: rgba(14, 34, 42, 212);
        border: 1px solid rgba(54, 217, 154, 105);
        border-radius: 14px;
    }}
    QFrame#glassCardDanger {{
        background-color: rgba(42, 18, 28, 218);
        border: 1px solid rgba(255, 93, 108, 120);
        border-radius: 14px;
    }}
    QFrame#glassCardWarn {{
        background-color: rgba(40, 31, 18, 212);
        border: 1px solid rgba(243, 189, 89, 110);
        border-radius: 14px;
    }}
    QPushButton#navBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 10px;
        text-align: left;
        padding: 10px 14px;
        font-size: 13px;
        font-weight: 500;
        color: {TEXT_SECONDARY};
    }}
    QPushButton#navBtn:hover {{
        background-color: rgba(147, 164, 186, 22);
        color: {TEXT_PRIMARY};
    }}
    QPushButton#navBtn[active="true"] {{
        background-color: {ACCENT_SOFT};
        border: 1px solid rgba(85, 200, 255, 80);
        color: {ACCENT};
        font-weight: 600;
    }}
    QPushButton#primaryBtn {{
        background-color: {ACCENT};
        color: #07101E;
        border: none;
        border-radius: 9px;
        padding: 9px 18px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#primaryBtn:hover {{ background-color: #7AD6FF; }}
    QPushButton#primaryBtn:disabled {{ background-color: #2A3B55; color: #6B7E98; }}
    QPushButton#secondaryBtn {{
        background-color: rgba(147, 164, 186, 24);
        color: {TEXT_PRIMARY};
        border: 1px solid {GLASS_BORDER};
        border-radius: 9px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton#secondaryBtn:hover {{
        background-color: rgba(147, 164, 186, 42);
        border-color: rgba(85, 200, 255, 95);
    }}
    QPushButton#dangerBtn {{
        background-color: {DANGER_SOFT};
        color: {DANGER};
        border: 1px solid rgba(255, 93, 108, 100);
        border-radius: 9px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#dangerBtn:hover {{
        background-color: rgba(255, 93, 108, 70);
    }}
    QPushButton#titleBarBtn {{
        background: transparent;
        border: none;
        border-radius: 6px;
        padding: 4px 8px;
    }}
    QPushButton#titleBarBtn:hover {{
        background-color: rgba(147, 164, 186, 30);
    }}
    QPushButton#titleBarClose:hover {{
        background-color: {DANGER};
    }}
    QLabel#pageTitle {{
        font-size: 22px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
    }}
    QLabel#pageSubtitle {{
        font-size: 13px;
        color: {TEXT_SECONDARY};
    }}
    QLabel#sectionTitle {{
        font-size: 14px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
    }}
    QLabel#metricValue {{
        font-size: 22px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
    }}
    QLabel#metricLabel {{
        font-size: 11px;
        font-weight: 600;
        color: {TEXT_SECONDARY};
        letter-spacing: 0.5px;
    }}
    QLabel#muted {{
        font-size: 12px;
        color: {TEXT_SECONDARY};
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
        background-color: rgba(11, 17, 32, 220);
        border: 1px solid {GLASS_BORDER};
        border-radius: 8px;
        padding: 7px 10px;
        font-size: 13px;
        color: {TEXT_PRIMARY};
        selection-background-color: {ACCENT};
        selection-color: #07101E;
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border-color: {ACCENT};
    }}
    QComboBox QAbstractItemView {{
        background-color: {BG_SECONDARY};
        border: 1px solid {GLASS_BORDER};
        selection-background-color: {ACCENT_SOFT};
        selection-color: {ACCENT};
    }}
    QListWidget {{
        background-color: rgba(11, 17, 32, 180);
        border: 1px solid {GLASS_BORDER};
        border-radius: 8px;
        padding: 4px;
        font-size: 12px;
    }}
    QListWidget::item {{ padding: 5px 8px; border-radius: 5px; }}
    QListWidget::item:selected {{ background-color: {ACCENT_SOFT}; color: {ACCENT}; }}
    QSlider::groove:horizontal {{
        height: 5px;
        background: rgba(147, 164, 186, 55);
        border-radius: 3px;
    }}
    QSlider::sub-page:horizontal {{
        background: {ACCENT};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        width: 15px;
        height: 15px;
        margin: -5px 0;
        border-radius: 8px;
        background: {TEXT_PRIMARY};
        border: 2px solid {ACCENT};
    }}
    QProgressBar {{
        background-color: rgba(147, 164, 186, 40);
        border: none;
        border-radius: 4px;
        height: 8px;
        text-align: center;
        font-size: 10px;
    }}
    QProgressBar::chunk {{
        background-color: {ACCENT};
        border-radius: 4px;
    }}
    QTableWidget {{
        background-color: rgba(11, 17, 32, 160);
        border: 1px solid {GLASS_BORDER};
        border-radius: 10px;
        gridline-color: rgba(147, 164, 186, 22);
        font-size: 12px;
    }}
    QHeaderView::section {{
        background-color: {BG_SECONDARY};
        color: {TEXT_SECONDARY};
        border: none;
        border-bottom: 1px solid {GLASS_BORDER};
        padding: 8px 10px;
        font-size: 11px;
        font-weight: 600;
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QWidget#scrollBody {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(147, 164, 186, 65);
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{ background: rgba(85, 200, 255, 130); }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QToolTip {{
        background-color: {BG_SECONDARY};
        color: {TEXT_PRIMARY};
        border: 1px solid {GLASS_BORDER};
        padding: 6px 8px;
        border-radius: 6px;
        font-size: 12px;
    }}
    """
