#!/usr/bin/env python3
"""Live test of two consecutive Yasser Al-Dosari ayahs using production extraction.

Fetches official Quran Foundation chapter audio for Al-Kahf 18:109-110,
runs the production per-ayah preparation path, verifies that 18:109 uses the
official contiguous boundary and 18:110 uses the CTC final-ayah boundary,
then concatenates the two complete extracts for private listening review.
Never sends Telegram or publishes.
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepare_quran_review_batch_audio import (  # noqa: E402
    prepare_yasser_verse_files, probe,
)

SURAH = 18
AYAHS = [109, 110]
OUTPUT_DIR = ROOT / "output" / "yasser-18-109-110-contiguous"
CANDIDATE_DIR = OUTPUT_DIR / "candidate"
OUTPUT_AUDIO = OUTPUT_DIR / "yasser_18_109_110_contiguous.mp3"
OUTPUT_REPORT = OUTPUT_DIR / "report.json"


def main() -> None:
    if not os.environ.get("QF_CLIENT_ID", "").strip() or not os.environ.get("QF_CLIENT_SECRET", "").strip():
        raise RuntimeError("Missing Quran Foundation API credentials.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    from io import StringIO
    captured = StringIO()
    with contextlib.redirect_stdout(captured):
        durations, processed, files, alignment_files, alignment_offsets = (
            prepare_yasser_verse_files(
                SURAH, AYAHS, CANDIDATE_DIR, max_combined_seconds=60.0,
            )
        )
    boundary_log = captured.getvalue()
    expected_109 = "[YASSER_BOUNDARY] surah=18 ayah=109 method=official_provider_contiguous_interval"
    expected_110 = "[YASSER_BOUNDARY] surah=18 ayah=110 method=ctc_verified_final_ayah"
    if expected_109 not in boundary_log or expected_110 not in boundary_log:
        raise RuntimeError(
            "The live extraction did not exercise both expected boundary methods. "
            "Refusing to label the two-ayah test verified.\n" + boundary_log
        )
    if set(files) != {"109", "110"} or set(processed) != {"109", "110"}:
        raise RuntimeError(f"Expected two complete ayah extracts; got {sorted(files)}.")

    concat_list = OUTPUT_DIR / "concat.txt"
    concat_list.write_text(
        "".join(f"file '{Path(files[key]).resolve()}'\n" for key in ("109", "110")),
        encoding="utf-8",
    )
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c:a", "libmp3lame", "-q:a", "2", str(OUTPUT_AUDIO),
    ], check=True)
    combined_duration = probe(OUTPUT_AUDIO)
    if combined_duration < 1.0 or combined_duration > 60.0:
        raise RuntimeError(f"Combined two-ayah audio duration is invalid: {combined_duration:.3f}s.")

    report = {
        "status": "live_official_two_ayah_contiguous_audio_verified",
        "reciter": "Yasser Al-Dosari",
        "style": "Murattal",
        "qirat": "Hafs",
        "surah": SURAH,
        "ayahs": AYAHS,
        "source": "Quran Foundation official chapter recitation",
        "boundary_methods": {
            "18:109": "official_provider_contiguous_interval",
            "18:110": "ctc_verified_final_ayah",
        },
        "ayah_audio_durations_seconds": {key: round(value, 3) for key, value in processed.items()},
        "combined_duration_seconds": round(combined_duration, 3),
        "alignment_context_files": sorted(alignment_files),
        "alignment_context_offsets_seconds": alignment_offsets,
        "boundary_diagnostics": boundary_log.splitlines(),
        "telegram_sent": False,
        "tiktok_published": False,
        "production_branch_changed": False,
        "production_approved": False,
    }
    OUTPUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Private two-ayah listening file: {OUTPUT_AUDIO}")


if __name__ == "__main__":
    main()
