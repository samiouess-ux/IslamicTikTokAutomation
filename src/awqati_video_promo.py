"""Optional, OFF-by-default compact Awqati footer for Quran review videos."""
from __future__ import annotations

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def create_awqati_overlay(destination: Path) -> Path:
    """Create a discreet navy/gold footer with clear, restrained store marks."""
    width, height = 1080, 1920
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Compact centered footer: substantially smaller than the rejected first render.
    x0, y0, x1, y1 = 300, 1718, 780, 1820
    draw.rounded_rectangle(
        (x0, y0, x1, y1), radius=22,
        fill=(7, 20, 43, 238), outline=(213, 173, 76, 255), width=2,
    )
    gold = (229, 190, 94, 255)
    white = (250, 248, 240, 255)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    title = ImageFont.truetype(bold_path, 29)
    small = ImageFont.truetype(font_path, 15)
    label = ImageFont.truetype(bold_path, 14)

    draw.text((540, 1745), "Awqati", font=title, fill=gold, anchor="mm")
    draw.text((540, 1770), "Prayer & Quran Alarm", font=small, fill=white, anchor="mm")

    # Small monochrome store marks and readable labels; no oversized badge buttons.
    draw.rounded_rectangle((355, 1785, 515, 1810), radius=8,
                           fill=(255, 255, 255, 12), outline=(213, 173, 76, 210), width=1)
    draw.polygon([(369, 1791), (369, 1804), (381, 1797)], fill=gold)
    draw.text((447, 1798), "Google Play", font=label, fill=white, anchor="mm")

    draw.rounded_rectangle((565, 1785, 725, 1810), radius=8,
                           fill=(255, 255, 255, 12), outline=(213, 173, 76, 210), width=1)
    # Simple App Store 'A' mark drawn with strokes rather than a plain text glyph.
    draw.line((582, 1803, 590, 1790), fill=gold, width=3)
    draw.line((590, 1790, 598, 1803), fill=gold, width=3)
    draw.line((585, 1798, 595, 1798), fill=gold, width=2)
    draw.text((662, 1798), "App Store", font=label, fill=white, anchor="mm")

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
