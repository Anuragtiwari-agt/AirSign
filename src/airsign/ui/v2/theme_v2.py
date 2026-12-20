"""AirSign 2.0 centralized Fluent dark glassmorphism design tokens, QSS, and SVG icons."""

from __future__ import annotations

from PySide6.QtGui import QIcon

from airsign.ui.theme import (
    make_brand_icon,
    make_tray_icon,
    render_svg_pixmap,
    shutter_frame_svg,
)

# Canonical AirSign 2.0 Design System Palette
BG_PRIMARY = "#0B1120"
BG_SECONDARY = "#111C2E"
SURFACE = "#17243A"
SURFACE_GLASS = "rgba(23, 36, 58, 212)"
SURFACE_HOVER = "rgba(31, 48, 76, 232)"
BORDER_SUBTLE = "rgba(147, 164, 186, 42)"
ACCENT = "#55C8FF"
ACCENT_SOFT = "rgba(85, 200, 255, 34)"
SUCCESS = "#36D99A"
SUCCESS_SOFT = "rgba(54, 217, 154, 34)"
WARNING = "#F3BD59"
WARNING_SOFT = "rgba(243, 189, 89, 34)"
DANGER = "#FF5D6C"
DANGER_SOFT = "rgba(255, 93, 108, 36)"
TEXT_PRIMARY = "#F2F6FC"
TEXT_SECONDARY = "#93A4BA"
TEXT_MUTED = "#657994"

__all__ = [
    "ACCENT",
    "ACCENT_SOFT",
    "BG_PRIMARY",
    "BG_SECONDARY",
    "BORDER_SUBTLE",
    "DANGER",
    "DANGER_SOFT",
    "SUCCESS",
    "SUCCESS_SOFT",
    "SURFACE",
    "SURFACE_GLASS",
    "SURFACE_HOVER",
    "TEXT_MUTED",
    "TEXT_PRIMARY",
    "TEXT_SECONDARY",
    "WARNING",
    "WARNING_SOFT",
    "build_v2_stylesheet",
    "make_brand_icon",
    "make_tray_icon",
    "make_v2_icon",
    "render_svg_pixmap",
    "shutter_frame_svg",
]

_V2_ICONS: dict[str, str] = {
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "live": '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2.5"/>',
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><line x1="12" y1="12" x2="18" y2="6"/><circle cx="12" cy="12" r="1.2"/>',
    "detection": '<circle cx="12" cy="12" r="3.2"/><path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7z"/>',
    "protection": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "appguard": '<rect x="3" y="3" width="18" height="18" rx="3"/><line x1="3" y1="9" x2="21" y2="9"/><circle cx="7" cy="6" r="1"/><circle cx="11" cy="6" r="1"/>',
    "gestures": '<path d="M18 11V6a2 2 0 0 0-4 0v4M14 10V4a2 2 0 0 0-4 0v6M10 10.5V6a2 2 0 0 0-4 0v8l-1.5-1.5a2 2 0 0 0-2.8 2.8l5 5A6 6 0 0 0 11 22h2a6 6 0 0 0 6-6v-5a2 2 0 0 0-1-0Z"/>',
    "automation": '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 15"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "performance": '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
    "privacy": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "about": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
}


def make_v2_icon(name: str, color: str = TEXT_SECONDARY, size: int = 18) -> QIcon:
    body = _V2_ICONS.get(name, _V2_ICONS["overview"])
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    return QIcon(render_svg_pixmap(svg, size))


def build_v2_stylesheet() -> str:
    return f"""
QWidget {{
    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
    color: {TEXT_PRIMARY};
    font-size: 13px;
}}
QMainWindow, QWidget#v2Root {{
    background-color: {BG_PRIMARY};
}}
QFrame#v2Sidebar {{
    background-color: {BG_SECONDARY};
    border-right: 1px solid {BORDER_SUBTLE};
}}
QFrame#v2TopBar {{
    background-color: rgba(17, 28, 46, 224);
    border-bottom: 1px solid {BORDER_SUBTLE};
}}
QLabel#v2NavSection {{
    color: {TEXT_MUTED};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
    padding: 8px 14px 2px 14px;
}}
QPushButton#v2NavBtn {{
    background: transparent;
    color: {TEXT_SECONDARY};
    border: none;
    border-radius: 8px;
    text-align: left;
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#v2NavBtn:hover {{
    background-color: rgba(85, 200, 255, 18);
    color: {TEXT_PRIMARY};
}}
QPushButton#v2NavBtn[active="true"] {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    font-weight: 600;
    border-left: 3px solid {ACCENT};
}}
QFrame#v2Card {{
    background-color: {SURFACE_GLASS};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 14px;
}}
QFrame#v2CardSafe {{
    background-color: rgba(20, 44, 46, 210);
    border: 1px solid rgba(54, 217, 154, 90);
    border-radius: 14px;
}}
QFrame#v2CardDanger {{
    background-color: rgba(54, 22, 34, 215);
    border: 1px solid rgba(255, 93, 108, 105);
    border-radius: 14px;
}}
QFrame#v2CardWarn {{
    background-color: rgba(52, 42, 22, 210);
    border: 1px solid rgba(243, 189, 89, 100);
    border-radius: 14px;
}}
QLabel#v2PageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}
QLabel#v2PageSub {{
    font-size: 13px;
    color: {TEXT_SECONDARY};
}}
QLabel#v2SectionTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}
QLabel#v2Muted {{
    font-size: 12px;
    color: {TEXT_SECONDARY};
}}
QPushButton#v2PrimaryBtn {{
    background-color: {ACCENT};
    color: {BG_PRIMARY};
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 700;
}}
QPushButton#v2PrimaryBtn:hover {{
    background-color: #7AD6FF;
}}
QPushButton#v2SecondaryBtn {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}}
QPushButton#v2SecondaryBtn:hover {{
    background-color: {SURFACE_HOVER};
    border-color: rgba(85, 200, 255, 110);
}}
QPushButton#v2DangerBtn {{
    background-color: {DANGER_SOFT};
    color: {DANGER};
    border: 1px solid rgba(255, 93, 108, 110);
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
}}
QPushButton#v2DangerBtn:hover {{
    background-color: {DANGER};
    color: {BG_PRIMARY};
}}
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox, QTimeEdit {{
    background-color: {BG_PRIMARY};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 5px 10px;
}}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: rgba(85, 200, 255, 100);
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT_SOFT};
    selection-color: {ACCENT};
    border: 1px solid {BORDER_SUBTLE};
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: rgba(147, 164, 186, 52);
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    background: {TEXT_PRIMARY};
    border: 2px solid {ACCENT};
}}
QTableWidget {{
    background-color: rgba(11, 17, 32, 160);
    alternate-background-color: rgba(23, 36, 58, 110);
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
    gridline-color: rgba(147, 164, 186, 20);
}}
QHeaderView::section {{
    background-color: {SURFACE};
    color: {TEXT_SECONDARY};
    border: none;
    border-bottom: 1px solid {BORDER_SUBTLE};
    padding: 7px 10px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
}}
QScrollArea {{
    background-color: transparent;
    border: none;
}}
QWidget#v2NavHost {{
    background-color: {BG_SECONDARY};
}}
QWidget#v2PageScrollHost {{
    background-color: {BG_PRIMARY};
}}
QScrollBar:horizontal {{
    height: 0px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
}}
QScrollBar::handle:vertical {{
    background: rgba(147, 164, 186, 75);
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QProgressBar {{
    background-color: rgba(147, 164, 186, 40);
    border: none;
    border-radius: 4px;
}}
QProgressBar::chunk {{
    background-color: {ACCENT};
    border-radius: 4px;
}}
QTabWidget::pane {{
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
    background-color: {SURFACE_GLASS};
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_SECONDARY};
    padding: 8px 14px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
    font-weight: 600;
}}
"""
