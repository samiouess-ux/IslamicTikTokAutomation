"""Optional, OFF-by-default Awqati banner overlay for Quran review videos."""
from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
BANNER_SOURCE = REPOSITORY_ROOT / "awqati_banner_overlay.png"


def create_awqati_overlay(destination: Path) -> Path:
    """Place the committed transparent Awqati artwork unchanged over a 9:16 canvas."""
    if not BANNER_SOURCE.is_file():
        raise FileNotFoundError(
            f"Awqati banner asset is missing: {BANNER_SOURCE}. "
            "Add awqati_banner_overlay.png to the repository root."
        )

    canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    with Image.open(BANNER_SOURCE) as source:
        banner = source.convert("RGBA")

    # Keep the artwork intact; only scale it proportionally to fit the lower safe area.
    banner.thumbnail((760, 460), Image.Resampling.LANCZOS)
    x = (canvas.width - banner.width) // 2
    y = canvas.height - banner.height - 86
    canvas.alpha_composite(banner, (x, y))

    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination)
    return destination


def apply_awqati_overlay(video_path: Path) -> None:
    """Overlay the committed banner for the full video, preserving the original audio."""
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
