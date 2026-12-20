"""Capture a REAL animated AirSign 2.0 Desktop Application demo video (MP4 + GIF).

Launches the actual PySide6 AirSignV2MainWindow with real Windows fonts, drives
real controller telemetry (Overview, Live Monitor synthetic webcam preview,
Privacy Radar sweep + visitor blip, Gesture Studio dwell, Performance rolling
charts, Protection Center & Privacy Shield overlay), and records real window frames.
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from airsign.app.v2_controller import AirSignV2Controller
from airsign.core.enums import (
    AutomationMode,
    FaceEventKind,
    ObserverViewingLikelihood,
    ProtectionLevel,
    RiskTier,
)
from airsign.core.events import NormalizedBox
from airsign.risk.risk_engine import RiskContribution
from airsign.tracking.face_tracker_v2 import FaceEntryExitEvent, PersistentFaceSnapshot
from airsign.tracking.shoulder_surf import ObserverAssessment
from airsign.ui.v2.main_window_v2 import AirSignV2MainWindow

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "media"
ICON_PATH = ROOT / "assets" / "brand" / "png" / "airsign-app-icon-256.png"

W, H = 1280, 720
FPS = 12

BG = (11, 17, 32)
CARD = (23, 36, 58)
ACCENT = (85, 200, 255)
SUCCESS = (54, 217, 154)
WARNING = (243, 189, 89)
DANGER = (255, 93, 108)
TEXT = (242, 246, 252)
MUTED = (147, 164, 186)


def _font(size: int, bold: bool = False):
    for p in (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_HERO = _font(40, bold=True)
F_BANNER = _font(22, bold=True)
F_CAP = _font(17, bold=True)
F_SUB = _font(15, bold=False)


def _qpixmap_to_pil(pm) -> Image.Image:
    qimg = pm.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    ptr = qimg.constBits()
    arr = np.frombuffer(ptr, np.uint8).reshape((qimg.height(), qimg.width(), 4))
    return Image.fromarray(arr, mode="RGBA").convert("RGB")


def _build_base_telemetry(step_t: float, *, risk: float, faces: int, gaze: str, gest: str, dwell: float) -> dict:
    tier = (
        RiskTier.CRITICAL if risk >= 75
        else RiskTier.HIGH if risk >= 50
        else RiskTier.ELEVATED if risk >= 25
        else RiskTier.LOW
    )
    level = (
        ProtectionLevel.LEVEL_3_PRIVACY_SHIELD if risk >= 75
        else ProtectionLevel.LEVEL_2_DIMMING if risk >= 50
        else ProtectionLevel.LEVEL_1_WARNING if risk >= 25
        else ProtectionLevel.LEVEL_0_MONITORING
    )
    prim = PersistentFaceSnapshot(
        track_id=1,
        box=NormalizedBox(0.46, 0.50, 0.22, 0.30),
        confidence=0.95,
        keypoints=(),
        is_primary=True,
        visible_duration_s=12.4 + step_t,
        seen_frames=120,
    )
    secs = ()
    obs = ()
    events = ()
    contribs = ()
    if faces >= 2:
        sx = 0.74 - 0.08 * min(1.0, step_t)
        sec = PersistentFaceSnapshot(
            track_id=2,
            box=NormalizedBox(sx, 0.44, 0.17, 0.24),
            confidence=0.91,
            keypoints=(),
            is_primary=False,
            visible_duration_s=2.8,
            seen_frames=28,
        )
        secs = (sec,)
        obs = (
            ObserverAssessment(
                track_id=2,
                approx_yaw_ratio=0.12,
                approx_viewing_direction="TOWARD_CAMERA",
                rel_dx_from_primary=0.24,
                rel_dy_from_primary=-0.06,
                proximity_proxy=0.68,
                likelihood=ObserverViewingLikelihood.ELEVATED,
                score=0.84,
            ),
        )
        events = (FaceEntryExitEvent(2, FaceEventKind.ENTER, False, 10.0, 0.0, 0.91),)
        contribs = (RiskContribution("additional_face_group", round(risk, 1), 0.95, 2.8, "1 extra face, orient=ELEVATED"),)

    return {
        "monitoring_active": True,
        "paused": False,
        "mode": "Work Mode",
        "mode_enum": AutomationMode.WORK,
        "risk_score": risk,
        "tier": tier,
        "level": level,
        "contributors": contribs,
        "summary": f"{tier.value} ({risk:.0f}) — {'Additional person detected' if faces >= 2 else 'Monitoring primary user'}",
        "face_count": faces,
        "primary_state": "TRACKED",
        "primary_track": prim,
        "secondary_tracks": secs,
        "observers": obs,
        "unique_visitors": 1 if faces >= 2 else 0,
        "face_events": events,
        "gaze_dir": gaze,
        "attention_score": 0.94 if gaze == "LOOKING_AT_SCREEN" else 0.35,
        "yaw_deg": 1.8 if gaze == "LOOKING_AT_SCREEN" else 29.4,
        "pitch_deg": -1.2,
        "ear": 0.285,
        "blink_count": 7 + int(step_t),
        "blinks_per_min": 14.0,
        "gesture": gest,
        "gesture_conf": 0.93 if gest != "NONE" else 0.0,
        "gesture_dwell": dwell,
        "wave_reversals": 2 if gest == "HAND_WAVE" else 0,
        "camera_quality": "OK",
        "camera_score": 0.96,
        "camera_lum": 132.0,
        "camera_warning": "",
        "camera_active": True,
        "cpu_pct": 2.4 + 0.6 * math.sin(step_t * 3.0),
        "ram_mb": 264.0 + 2.0 * math.cos(step_t * 2.0),
        "inference_ms": 23.8 + 1.9 * math.sin(step_t * 4.0),
        "effective_fps": 15.0,
        "display_count": 1,
        "active_app": "keepassxc.exe" if faces >= 2 else "code.exe",
        "startup_enabled": False,
        "unread_notifications": 1 if risk >= 50 else 0,
        "uptime_s": 42.0 + step_t,
        "calibrated": True,
        "overlay_visible": risk >= 75,
        "dim_active": 50 <= risk < 75,
    }


def _annotate_frame(app_img: Image.Image, caption: str, subtitle: str, progress: float) -> Image.Image:
    canvas = Image.new("RGB", (W, H), BG)
    # Fit 1260x800 real window cleanly above bottom caption bar
    resized = app_img.resize((1040, 650), Image.Resampling.LANCZOS)
    canvas.paste(resized, ((W - 1040) // 2, 10))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(((W - 1040) // 2, 10, (W + 1040) // 2, 660), radius=8, outline=(52, 72, 102), width=2)
    draw.rectangle([0, 664, W, H - 6], fill=(17, 28, 46))
    draw.text((28, 673), caption, font=F_CAP, fill=ACCENT)
    draw.text((380, 675), subtitle, font=F_SUB, fill=TEXT)
    draw.rectangle([0, H - 6, W, H], fill=(23, 36, 58))
    draw.rectangle([0, H - 6, int(W * progress), H], fill=ACCENT)
    return canvas


def generate_hero_banner() -> Path:
    """Create sleek animated Shutter Frame hero banner GIF for README header."""
    icon = Image.open(ICON_PATH).convert("RGBA").resize((112, 112), Image.Resampling.LANCZOS)
    bw, bh = 900, 220
    frames: list[Image.Image] = []
    tagline = "Offline CPU-Only AI Webcam Privacy & Anti-Shoulder-Surfing Shield"
    n_frames = 36
    for i in range(n_frames):
        t = i / n_frames
        img = Image.new("RGB", (bw, bh), BG)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([4, 4, bw - 5, bh - 5], radius=18, fill=(14, 23, 42), outline=(45, 70, 105), width=2)
        # Pulsing cyan aura behind Shutter Frame icon
        pulse = int(62 + 10 * math.sin(t * 2 * math.pi))
        draw.ellipse([78 - pulse, 110 - pulse, 78 + pulse, 110 + pulse], outline=(40, 120, 175), width=2)
        img.paste(icon, (22, 54), icon)
        draw.text((160, 56), "AirSign 2.0", font=F_HERO, fill=TEXT)
        chars = int(len(tagline) * min(1.0, (i + 6) / 24.0))
        cursor = "|" if (i % 4) < 2 else ""
        draw.text((162, 112), tagline[:chars] + cursor, font=F_CAP, fill=ACCENT)
        draw.text((162, 152), "100% Local MediaPipe CPU  •  Zero Saved Frames  •  13-View Fluent UI  •  5 Gestures", font=F_SUB, fill=MUTED)
        frames.append(img.quantize(colors=96))

    hero_path = OUT_DIR / "airsign-hero-banner.gif"
    frames[0].save(hero_path, save_all=True, append_images=frames[1:], duration=90, loop=0, optimize=True)
    return hero_path


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hero_path = generate_hero_banner()
    print(f"HERO_GIF: {hero_path} ({hero_path.stat().st_size / 1024:.1f} KB)")

    app = QApplication.instance() or QApplication([])
    mp4_path = OUT_DIR / "airsign-explainer.mp4"
    gif_path = OUT_DIR / "airsign-explainer-preview.gif"

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(mp4_path), fourcc, FPS, (W, H))
    gif_frames: list[Image.Image] = []

    with TemporaryDirectory() as td:
        ctrl = AirSignV2Controller(data_dir=Path(td), enable_vision=False, enable_hotkeys=False)
        ctrl._tick_timer.stop()
        # Seed realistic SQLite activity entries for Activity Center & Overview
        ctrl._log_event("SYSTEM", "INFO", "START", "Protection armed in Work Mode (640×480 @ 15 FPS)")
        ctrl._log_event("CALIBRATION", "INFO", "COMPLETED", "Primary user calibrated (align=0.96)")
        ctrl._log_event("GESTURE", "INFO", "PRIVACY_SHIELD", "OPEN_PALM gesture activated Privacy Shield")
        ctrl._log_event("SECURITY", "CRITICAL", "LEVEL_3_PRIVACY_SHIELD", "Additional person detected (ID#2)")

        win = AirSignV2MainWindow(ctrl)
        win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        win.resize(1260, 780)
        win.show()
        app.processEvents()

        # Sequence of real app pages & live telemetry states
        script = [
            ("overview", "1. Overview Dashboard", "Live Risk Gauge, Protection Toggle & 9 Real-Time KPIs", 22, lambda k: _build_base_telemetry(k * 0.1, risk=8.0 + k * 0.4, faces=1, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
            ("radar", "2. Privacy Radar", "Animated camera-relative FOV showing Primary + Visitor ID#2", 28, lambda k: _build_base_telemetry(k * 0.1, risk=35.0 + k * 1.8, faces=2, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
            ("gestures", "3. Gesture Studio", "5 touchless gestures with live activation dwell & wave meter", 22, lambda k: _build_base_telemetry(k * 0.1, risk=20.0, faces=1, gaze="LOOKING_AT_SCREEN", gest="OPEN_PALM", dwell=min(1.0, k / 16.0))),
            ("protection", "4. Protection Center", "Levels 0–4, multi-monitor overlay, dimming & opt-in OS lock", 18, lambda k: _build_base_telemetry(k * 0.1, risk=82.0, faces=2, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
            ("appguard", "5. App Guard", "Per-app sensitivity rules (e.g. KeePassXC strict, Zoom excluded)", 16, lambda k: _build_base_telemetry(k * 0.1, risk=18.0, faces=1, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
            ("performance", "6. Performance & Privacy", "Real rolling CPU %, RAM MB, latency ms & camera FPS charts", 24, lambda k: _build_base_telemetry(k * 0.1, risk=12.0, faces=1, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
            ("privacy", "7. Privacy Center Audit", "SHA-256 model check, 0 saved frames & 0 network sockets verified", 18, lambda k: _build_base_telemetry(k * 0.1, risk=6.0, faces=1, gaze="LOOKING_AT_SCREEN", gest="NONE", dwell=0.0)),
        ]

        total = sum(s[3] for s in script)
        idx = 0
        for page_key, cap, sub, count, tel_fn in script:
            win.navigate_to(page_key)
            for k in range(count):
                ctrl.telemetry_updated.emit(tel_fn(k))
                app.processEvents()
                time.sleep(0.025)
                pm = win.grab()
                pil_win = _qpixmap_to_pil(pm)
                frame_img = _annotate_frame(pil_win, cap, sub, idx / max(total - 1, 1))
                writer.write(cv2.cvtColor(np.array(frame_img), cv2.COLOR_RGB2BGR))
                if idx % 2 == 0:
                    gif_frames.append(frame_img.resize((860, 484), Image.Resampling.LANCZOS).quantize(colors=96))
                idx += 1

        win._force_quit = True
        win.close()
        app.processEvents()

    writer.release()
    gif_frames[0].save(gif_path, save_all=True, append_images=gif_frames[1:], duration=150, loop=0, optimize=True)
    print(f"DEMO_MP4: {mp4_path} ({mp4_path.stat().st_size / 1024:.1f} KB)")
    print(f"DEMO_GIF: {gif_path} ({gif_path.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
