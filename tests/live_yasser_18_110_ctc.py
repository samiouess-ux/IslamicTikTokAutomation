#!/usr/bin/env python3
"""Live, private CTC verification of Yasser Al-Dosari's final Al-Kahf ayah.

Downloads the official Quran Foundation chapter source, verifies every canonical
Hafs word in 18:110 with the production CTC resolver, and exports only the
verified ayah clip plus a diagnostic report. Never sends Telegram or publishes.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.auth import HTTPBasicAuth

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepare_quran_review_batch_audio import (  # noqa: E402
    QF_AUTH_URL, QF_API_BASE, _qf_json, _resolve_yasser_reciter,
    probe, resolve_yasser_ayah_ctc_boundaries,
)

SURAH = 18
AYAH = 110
OUTPUT_DIR = ROOT / "output" / "yasser-18-110-live-ctc"
OUTPUT_AUDIO = OUTPUT_DIR / "yasser_18_110_ctc_verified.mp3"
OUTPUT_REPORT = OUTPUT_DIR / "report.json"


def main() -> None:
    client_id = os.environ.get("QF_CLIENT_ID", "").strip()
    client_secret = os.environ.get("QF_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Missing QF_CLIENT_ID or QF_CLIENT_SECRET.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="yasser-18-110-live-") as temporary:
        chapter_path = Path(temporary) / "yasser_surah_18.mp3"
        with requests.Session() as session:
            session.headers.update({"User-Agent": "IslamicTikTokAutomation/1.0"})
            token_data = _qf_json(
                session, "POST", f"{QF_AUTH_URL}/oauth2/token",
                auth=HTTPBasicAuth(client_id, client_secret),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "client_credentials", "scope": "content.audio.read"},
            )
            token = token_data.get("access_token")
            if not isinstance(token, str) or not token:
                raise RuntimeError("Quran Foundation OAuth token is missing.")
            headers = {
                "x-auth-token": token, "x-client-id": client_id,
                "Accept": "application/json",
            }
            reciter = _resolve_yasser_reciter(_qf_json(
                session, "GET", f"{QF_API_BASE}/resources/chapter_reciters",
                params={"language": "en"}, headers=headers,
            ))
            chapter = _qf_json(
                session, "GET",
                f"{QF_API_BASE}/chapter_recitations/{reciter['id']}/{SURAH}",
                params={"segments": "true"}, headers=headers,
            )
            audio_file = chapter.get("audio_file")
            if not isinstance(audio_file, dict):
                raise RuntimeError("Quran Foundation returned no chapter audio_file.")
            audio_url = audio_file.get("audio_url")
            timestamps = audio_file.get("timestamps")
            if not isinstance(audio_url, str) or urlparse(audio_url).scheme != "https":
                raise RuntimeError("Official chapter audio URL is not valid HTTPS.")
            if not isinstance(timestamps, list):
                raise RuntimeError("Official verse timestamps are missing.")
            matches = [
                item for item in timestamps
                if isinstance(item, dict) and item.get("verse_key") == f"{SURAH}:{AYAH}"
            ]
            if len(matches) != 1:
                raise RuntimeError(f"Expected exactly one official interval for 18:110; found {len(matches)}.")
            start_ms = matches[0].get("timestamp_from")
            end_ms = matches[0].get("timestamp_to")
            if not isinstance(start_ms, int) or not isinstance(end_ms, int) or end_ms <= start_ms:
                raise RuntimeError("Official 18:110 timestamp interval is invalid.")
            provider_start, provider_end = start_ms / 1000.0, end_ms / 1000.0

            total = 0
            with session.get(audio_url, stream=True, timeout=(20, 120)) as response:
                response.raise_for_status()
                with chapter_path.open("wb") as target:
                    for chunk in response.iter_content(1024 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > 250 * 1024 * 1024:
                            raise RuntimeError("Official chapter audio exceeds the 250 MiB safety limit.")
                        target.write(chunk)

        chapter_duration = probe(chapter_path)
        resolved_start, resolved_end = resolve_yasser_ayah_ctc_boundaries(
            chapter_path, SURAH, AYAH, provider_start, provider_end
        )
        if not (0 <= resolved_start < resolved_end <= chapter_duration):
            raise RuntimeError("Resolved 18:110 boundaries fall outside the official chapter audio.")

        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{resolved_start:.3f}", "-i", str(chapter_path),
            "-t", f"{resolved_end - resolved_start:.3f}",
            "-map", "0:a:0", "-c:a", "libmp3lame", "-q:a", "2",
            str(OUTPUT_AUDIO),
        ], check=True)
        clip_duration = probe(OUTPUT_AUDIO)
        if clip_duration < 0.5 or clip_duration > 90:
            raise RuntimeError(f"Verified ayah clip duration is implausible: {clip_duration:.3f}s.")

        from quran_word_align.align import mushaf_words
        canonical_words = mushaf_words("hafs").get((SURAH, AYAH)) or []
        report = {
            "status": "live_official_audio_ctc_verified",
            "reciter": reciter.get("name"),
            "chapter_reciter_id": reciter.get("id"),
            "style": reciter.get("style"),
            "qirat": reciter.get("qirat"),
            "reference": "18:110",
            "canonical_hafs_word_count": len(canonical_words),
            "provider_interval_seconds": [round(provider_start, 3), round(provider_end, 3)],
            "official_chapter_duration_seconds": round(chapter_duration, 3),
            "ctc_verified_interval_seconds": [round(resolved_start, 3), round(resolved_end, 3)],
            "verified_clip_duration_seconds": round(clip_duration, 3),
            "boundary_method": "short_crop_ctc_with_neighbor_words",
            "source": "Quran Foundation official Yasser Al-Dosari Murattal/Hafs chapter audio",
            "telegram_sent": False,
            "tiktok_published": False,
            "production_branch_changed": False,
            "production_approved": False,
        }
        OUTPUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"Verified listening clip: {OUTPUT_AUDIO}")


if __name__ == "__main__":
    main()
