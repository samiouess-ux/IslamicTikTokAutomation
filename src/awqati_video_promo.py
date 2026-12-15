"""Optional, OFF-by-default Awqati promotional footer for Quran review videos."""
from __future__ import annotations

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def create_awqati_overlay(destination: Path) -> Path:
    """Create a compact navy/gold footer with clearly labeled store marks."""
    width, height = 1080, 1920
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Keep the banner inside the lower safe area; Quran text/audio layers are untouched.
    x0, y0, x1, y1 = 185, 1690, 895, 1825
    draw.rounded_rectangle((x0, y0, x1, y1), radius=28,
                           fill=(7, 20, 43, 238), outline=(213, 173, 76, 255), width=3)
    gold = (229, 190, 94, 255)
    white = (250, 248, 240, 255)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    title = ImageFont.truetype(bold_path, 39)
    small = ImageFont.truetype(font_path, 21)
    label = ImageFont.truetype(bold_path, 18)
    draw.text((540, 1724), "Awqati", font=title, fill=gold, anchor="mm")
    draw.text((540, 1765), "Prayer & Quran Alarm", font=small, fill=white, anchor="mm")
    # Store identifiers are drawn as simple original glyphs, not copied trademarks.
    draw.rounded_rectangle((300, 1790, 450, 1817), radius=10,
                           fill=(255, 255, 255, 24), outline=gold, width=1)
    draw.polygon([(316, 1796), (316, 1811), (329, 1803)], fill=white)
    draw.text((389, 1804), "Google Play", font=label, fill=white, anchor="mm")
    draw.rounded_rectangle((630, 1790, 780, 1817), radius=10,
                           fill=(255, 255, 255, 24), outline=gold, width=1)
    draw.text((650, 1803), "A", font=label, fill=white, anchor="mm")
    draw.text((716, 1804), "App Store", font=label, fill=white, anchor="mm")
    destination.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(destination)
    return destination


def apply_awqati_overlay(video_path: Path) -> None:
    """Overlay the optional footer while stream-copying the original audio."""
    overlay = create_awqati_overlay(video_path.with_name("awqati_promo_overlay.png"))
    temporary = video_path.with_name(video_path.stem + "_awqati_tmp.mp4")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_path), "-loop", "1", "-framerate", "30", "-i", str(overlay),
        "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto:shortest=1[v]",
        "-map", "[v]", "-map", "0:a:0", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "23", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(temporary),
    ], check=True)
    temporary.replace(video_path)
