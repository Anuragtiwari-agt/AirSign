"""Generate the AirSign 2.0 Explainer Video (MP4) and inline README GIF preview."""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "media"
ICON_PATH = ROOT / "assets" / "brand" / "png" / "airsign-app-icon-256.png"

W, H = 1280, 720
FPS = 15
TOTAL_FRAMES = 270  # 18 seconds

BG = (11, 17, 32)
CARD = (23, 36, 58)
CARD_ALT = (17, 28, 46)
BORDER = (52, 72, 102)
ACCENT = (85, 200, 255)
SUCCESS = (54, 217, 154)
WARNING = (243, 189, 89)
DANGER = (255, 93, 108)
TEXT = (242, 246, 252)
MUTED = (147, 164, 186)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_HERO = _font(44, bold=True)
F_TITLE = _font(32, bold=True)
F_SUB = _font(20, bold=False)
F_BODY = _font(18, bold=False)
F_BOLD = _font(19, bold=True)
F_SMALL = _font(14, bold=False)


def _draw_header(draw: ImageDraw.ImageDraw, scene_num: int, tag: str) -> None:
    draw.rectangle([0, 0, W, 62], fill=CARD_ALT)
    draw.line([(0, 62), (W, 62)], fill=BORDER, width=1)
    draw.text((34, 18), "AirSign 2.0  |  Explainer", font=F_BOLD, fill=TEXT)
    draw.text((300, 21), tag, font=F_SMALL, fill=ACCENT)
    draw.text((W - 150, 21), f"0{scene_num} / 06", font=F_SMALL, fill=MUTED)


def _draw_footer_bar(draw: ImageDraw.ImageDraw, frame_idx: int) -> None:
    pct = frame_idx / max(TOTAL_FRAMES - 1, 1)
    draw.rectangle([0, H - 8, W, H], fill=CARD_ALT)
    draw.rectangle([0, H - 8, int(W * pct), H], fill=ACCENT)


def _card(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int], outline: tuple[int, int, int] = BORDER) -> None:
    draw.rounded_rectangle(xy, radius=18, fill=CARD, outline=outline, width=2)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mp4_path = OUT_DIR / "airsign-explainer.mp4"
    gif_path = OUT_DIR / "airsign-explainer-preview.gif"

    icon = Image.open(ICON_PATH).convert("RGBA").resize((156, 156), Image.Resampling.LANCZOS)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(mp4_path), fourcc, FPS, (W, H))
    gif_frames: list[Image.Image] = []

    for i in range(TOTAL_FRAMES):
        sec = i / FPS
        scene = min(5, int(sec // 3.0))
        local_t = (sec % 3.0) / 3.0  # [0..1]

        img = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(img)

        if scene == 0:
            _draw_header(draw, 1, "OVERVIEW")
            _card(draw, (110, 130, W - 110, H - 100))
            img.paste(icon, (W // 2 - 78, 170), icon)
            draw.text((W // 2, 365), "AirSign 2.0", font=F_HERO, fill=TEXT, anchor="mm")
            draw.text((W // 2, 422), "Offline CPU-Only AI Webcam Privacy & Anti-Shoulder-Surfing Shield", font=F_SUB, fill=ACCENT, anchor="mm")
            draw.text((W // 2, 488), "Detects extra viewers  •  Tracks attention  •  5 Hand Gestures  •  Instant Screen Shield", font=F_BODY, fill=MUTED, anchor="mm")
            draw.rounded_rectangle((W // 2 - 220, 536, W // 2 + 220, 582), radius=22, fill=(20, 48, 46), outline=SUCCESS, width=2)
            draw.text((W // 2, 559), "100% Local  |  Zero Cloud  |  Zero Frame Storage", font=F_SMALL, fill=SUCCESS, anchor="mm")

        elif scene == 1:
            _draw_header(draw, 2, "LOCAL CPU VISION ENGINE")
            draw.text((70, 96), "Real-Time Multi-Rate CPU Pipeline", font=F_TITLE, fill=TEXT)
            draw.text((70, 138), "Runs entirely on your CPU using SHA-256 verified MediaPipe Tasks models — no GPU required.", font=F_BODY, fill=MUTED)
            boxes = [
                ("1. Webcam Capture", "640×480 @ 15 FPS\nBounded slot (no lag)\nObstruction & freeze check", ACCENT),
                ("2. Face & Tracking", "BlazeFace CPU\nCalibrated Primary Anchor\nPersistent Visitor IDs", SUCCESS),
                ("3. Gaze & Gestures", "478-pt Face Landmarker\nEAR Blink + Coarse Pose\n5 Hand Gestures", WARNING),
            ]
            for idx, (bt, bd, col) in enumerate(boxes):
                x0 = 70 + idx * 390
                _card(draw, (x0, 200, x0 + 355, 470), outline=col if idx <= int(local_t * 3) else BORDER)
                draw.text((x0 + 24, 228), bt, font=F_BOLD, fill=col)
                draw.multiline_text((x0 + 24, 278), bd, font=F_BODY, fill=TEXT, spacing=10)
            _card(draw, (70, 505, W - 70, 640))
            draw.text((100, 534), "Measured Hardware Performance (640×480 @ 15 FPS):", font=F_BOLD, fill=ACCENT)
            draw.text((100, 578), "p50 Latency: 23.98 ms   •   RAM: 268.1 MB   •   UI Startup: 746.4 ms   •   Saved Images: 0", font=F_SUB, fill=TEXT)

        elif scene == 2:
            _draw_header(draw, 3, "PRIVACY RADAR & OBSERVER DETECTION")
            draw.text((70, 96), "Camera-Relative Privacy Radar", font=F_TITLE, fill=TEXT)
            draw.text((70, 138), "Visualizes calibrated primary user and potential observer blips with Entry/Exit events.", font=F_BODY, fill=MUTED)
            _card(draw, (70, 190, 640, 650))
            cx, cy, r = 355, 415, 180
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BG, outline=ACCENT, width=2)
            draw.ellipse([cx - 120, cy - 120, cx + 120, cy + 120], outline=BORDER, width=1)
            draw.ellipse([cx - 60, cy - 60, cx + 60, cy + 60], outline=BORDER, width=1)
            draw.line([(cx - r, cy), (cx + r, cy)], fill=BORDER, width=1)
            draw.line([(cx, cy - r), (cx, cy + r)], fill=BORDER, width=1)
            ang = math.radians(-90 + local_t * 360)
            draw.line([(cx, cy), (cx + int(r * math.cos(ang)), cy + int(r * math.sin(ang)))], fill=ACCENT, width=3)
            draw.ellipse([cx - 10, cy + 10, cx + 10, cy + 30], fill=SUCCESS)
            draw.text((cx, cy + 44), "PRIMARY", font=F_SMALL, fill=SUCCESS, anchor="mm")
            ox = cx + int(95 * (1.2 - 0.4 * local_t))
            oy = cy - 75
            draw.ellipse([ox - 16, oy - 16, ox + 16, oy + 16], outline=DANGER, width=2)
            draw.ellipse([ox - 8, oy - 8, ox + 8, oy + 8], fill=DANGER)
            draw.text((ox, oy + 26), "VISITOR ID#2", font=F_SMALL, fill=DANGER, anchor="mm")

            _card(draw, (670, 190, W - 70, 650))
            draw.text((700, 224), "Live Entry / Exit & Orientation", font=F_BOLD, fill=ACCENT)
            lines = (
                "• [ENTER] ID#2 (VISITOR) conf=0.92\n"
                "• Orientation: TOWARD_CAMERA\n"
                "• Potential Exposure: ELEVATED\n"
                "• Epistemic Note: Coarse camera\n"
                "  orientation only — does not\n"
                "  prove screen text reading."
            )
            draw.multiline_text((700, 280), lines, font=F_BODY, fill=TEXT, spacing=12)

        elif scene == 3:
            _draw_header(draw, 4, "5 TOUCHLESS HAND GESTURES")
            draw.text((70, 96), "Gesture Studio — 5 Landmark Classifiers", font=F_TITLE, fill=TEXT)
            draw.text((70, 138), "Temporal dwell validation & cooldowns prevent accidental triggers.", font=F_BODY, fill=MUTED)
            gests = [
                ("OPEN_PALM", "Instant Privacy Shield", SUCCESS),
                ("TWO_FINGERS", "Pause / Resume Monitoring", ACCENT),
                ("THUMBS_UP", "Custom User Action", WARNING),
                ("CLOSED_FIST", "Compact Privacy Shield", DANGER),
                ("HAND_WAVE", "Horizontal Wrist Oscillation", ACCENT),
            ]
            for idx, (gn, ga, col) in enumerate(gests):
                y0 = 195 + idx * 90
                _card(draw, (70, y0, W - 70, y0 + 74), outline=col if idx == int(local_t * 5) else BORDER)
                draw.text((100, y0 + 23), gn, font=F_BOLD, fill=col)
                draw.text((370, y0 + 24), ga, font=F_BODY, fill=TEXT)
                fill_frac = min(1.0, max(0.15, (local_t * 5 - idx)))
                draw.rounded_rectangle((840, y0 + 26, 1170, y0 + 48), radius=8, fill=CARD_ALT)
                draw.rounded_rectangle((840, y0 + 26, 840 + int(330 * fill_frac), y0 + 48), radius=8, fill=col)

        elif scene == 4:
            _draw_header(draw, 5, "INTELLIGENT RISK ENGINE (LEVELS 0–4)")
            draw.text((70, 96), "Configurable Risk Scoring & Tiered Protection", font=F_TITLE, fill=TEXT)
            draw.text((70, 138), "De-duplicates correlated signals and requires explicit opt-in before OS locking.", font=F_BODY, fill=MUTED)
            score = int(15 + 75 * local_t)
            tier_txt, tcol = (
                ("CRITICAL — LEVEL 3 PRIVACY SHIELD", DANGER)
                if score >= 75
                else ("HIGH — LEVEL 2 SCREEN DIMMING", WARNING)
                if score >= 50
                else ("ELEVATED — LEVEL 1 WARNING", ACCENT)
                if score >= 25
                else ("LOW — LEVEL 0 MONITORING", SUCCESS)
            )
            _card(draw, (70, 195, 560, 640), outline=tcol)
            draw.text((315, 290), f"{score}", font=_font(96, bold=True), fill=tcol, anchor="mm")
            draw.text((315, 390), tier_txt, font=F_BOLD, fill=TEXT, anchor="mm")
            draw.text((315, 450), "Heuristic Risk Index (0–100)", font=F_SMALL, fill=MUTED, anchor="mm")

            levels = [
                ("LEVEL 0 (0–24)", "Monitoring only", SUCCESS),
                ("LEVEL 1 (25–49)", "Non-intrusive warning", ACCENT),
                ("LEVEL 2 (50–74)", "Click-through screen dimming", WARNING),
                ("LEVEL 3 (75–100)", "Multi-monitor fullscreen Privacy Shield", DANGER),
                ("LEVEL 4 (Opt-In)", "Windows LockWorkStation() emergency lock", DANGER),
            ]
            for idx, (lv, desc, col) in enumerate(levels):
                y0 = 195 + idx * 90
                _card(draw, (590, y0, W - 70, y0 + 74))
                draw.text((620, y0 + 24), lv, font=F_BOLD, fill=col)
                draw.text((840, y0 + 25), desc, font=F_BODY, fill=TEXT)

        else:
            _draw_header(draw, 6, "READY FOR WINDOWS")
            draw.text((70, 96), "AirSign 2.0 — Complete Windows Protection Suite", font=F_TITLE, fill=TEXT)
            items = [
                "• 13-View Windows 11 Dark Glassmorphism UI + Quick Shield Pill",
                "• App Guard (per-app sensitivity & meeting exclusions)",
                "• 5 Automation Modes (Work, Strict, Meeting, Presentation, Max Privacy) + Schedules",
                "• 10-Step First-Run Setup Wizard + System Tray",
                "• Signed-in User Only (No Admin)  •  91/91 Tests Passing (82% Coverage)",
            ]
            _card(draw, (70, 175, W - 70, 510), outline=ACCENT)
            draw.multiline_text((110, 215), "\n".join(items), font=F_SUB, fill=TEXT, spacing=18)
            _card(draw, (70, 535, W - 70, 645), outline=SUCCESS)
            draw.text((W // 2, 590), "Download Latest Recommended Release: AirSign-Setup-2.0.0.exe", font=F_TITLE, fill=SUCCESS, anchor="mm")

        _draw_footer_bar(draw, i)
        bgr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        writer.write(bgr)

        # Keep every 3rd frame (5 FPS) at 800x450 for crisp compact README preview GIF
        if i % 3 == 0:
            gif_frames.append(img.resize((800, 450), Image.Resampling.LANCZOS).quantize(colors=96))

    writer.release()
    gif_frames[0].save(
        gif_path,
        save_all=True,
        append_images=gif_frames[1:],
        duration=200,
        loop=0,
        optimize=True,
    )
    print(f"MP4: {mp4_path} ({mp4_path.stat().st_size / 1024:.1f} KB)")
    print(f"GIF: {gif_path} ({gif_path.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
