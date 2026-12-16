#!/usr/bin/env python3
"""Create a private, review-only Yasser Al-Dosari listening preview for Al-Ikhlas 112:1-4.

This script only retrieves and extracts timestamped Quran Foundation audio.
It does not render a video, send Telegram, or publish. The temporary full-chapter
source is deleted after the selected ayahs have been assembled.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.auth import HTTPBasicAuth

AUTH_URL = "https://oauth2.quran.foundation"
API_BASE = "https://apis.quran.foundation/content/api/v4"
CHAPTER = 112
VERSES = (1, 2, 3, 4)
WORK = Path("build/yasser_audio_review")
OUTPUT = Path("output/yasser_al_ikhlas_112_1_4_review.mp3")
REPORT = Path("output/yasser_al_ikhlas_112_1_4_report.json")


def normalized(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def field_name(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("translated_name") or "")
    return str(value or "")


def find_yasser_murattal_hafs(payload: dict) -> dict:
    reciters = payload.get("reciters")
    if not isinstance(reciters, list):
        raise RuntimeError("Quran Foundation returned an unexpected chapter-reciter list.")
    candidates = []
    for item in reciters:
        if not isinstance(item, dict):
            continue
        name = normalized(item.get("name") or "")
        has_yasser_name = (
            any(part in name for part in ("yasser", "yasir", "yaser"))
            and any(part in name for part in ("dosari", "dawsari", "dossari", "dosary", "dussary", "dussari"))
        )
        style = normalized(field_name(item.get("style")))
        qirat = normalized(field_name(item.get("qirat")))
        if has_yasser_name and "murattal" in style and "hafs" in qirat:
            candidates.append(item)
    if len(candidates) != 1:
        near_matches = []
        for item in reciters:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            n = normalized(name)
            if any(part in n for part in ("dosari", "dawsari", "dossari", "dosary", "dussary", "dussari", "yasser", "yasir", "yaser")):
                near_matches.append({
                    "name": name, "id": item.get("id"),
                    "style": field_name(item.get("style")), "qirat": field_name(item.get("qirat")),
                })
        raise RuntimeError(
            "Could not resolve exactly one Yasser Al-Dosari Murattal/Hafs reciter. "
            f"Close catalog matches={near_matches!r}. No guessed ID will be used."
        )
    selected = candidates[0]
    if not isinstance(selected.get("id"), int):
        raise RuntimeError("Resolved chapter reciter has no valid numeric chapter-reciter ID.")
    return selected


def request_json(session: requests.Session, method: str, url: str, **kwargs) -> dict:
    response = session.request(method, url, timeout=(15, 60), **kwargs)
    if response.status_code == 401:
        raise RuntimeError("Quran Foundation authentication failed (401).")
    if response.status_code == 403:
        raise RuntimeError("Quran Foundation denied content.audio.read (403).")
    if response.status_code == 429:
        raise RuntimeError("Quran Foundation rate limit reached (429).")
    response.raise_for_status()
    value = response.json()
    if not isinstance(value, dict):
        raise RuntimeError("Quran Foundation returned an unexpected JSON response.")
    return value


def main() -> None:
    client_id = os.environ.get("QF_CLIENT_ID", "").strip()
    client_secret = os.environ.get("QF_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Missing QF_CLIENT_ID or QF_CLIENT_SECRET GitHub Actions secret.")

    WORK.mkdir(parents=True, exist_ok=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    chapter_path = WORK / "temporary_chapter_112.mp3"
    OUTPUT.unlink(missing_ok=True)
    REPORT.unlink(missing_ok=True)
    try:
        with requests.Session() as session:
            session.headers.update({"User-Agent": "IslamicTikTokAutomation/1.0"})
            token_data = request_json(
                session, "POST", f"{AUTH_URL}/oauth2/token",
                auth=HTTPBasicAuth(client_id, client_secret),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "client_credentials", "scope": "content.audio.read"},
            )
            token = token_data.get("access_token")
            if not isinstance(token, str) or not token:
                raise RuntimeError("OAuth response did not contain an access token.")
            headers = {"x-auth-token": token, "x-client-id": client_id, "Accept": "application/json"}

            catalog = request_json(
                session, "GET", f"{API_BASE}/resources/chapter_reciters",
                params={"language": "en"}, headers=headers,
            )
            reciter = find_yasser_murattal_hafs(catalog)
            chapter_data = request_json(
                session, "GET", f"{API_BASE}/chapter_recitations/{reciter['id']}/{CHAPTER}",
                params={"segments": "true"}, headers=headers,
            )
            audio_file = chapter_data.get("audio_file")
            if not isinstance(audio_file, dict):
                raise RuntimeError("Chapter-recitation response has no audio_file object.")
            audio_url = audio_file.get("audio_url")
            timestamps = audio_file.get("timestamps")
            if not isinstance(audio_url, str) or urlparse(audio_url).scheme != "https":
                raise RuntimeError("Chapter audio URL is missing or is not HTTPS.")
            if not isinstance(timestamps, list):
                raise RuntimeError("Chapter-recitation response has no verse timestamps.")

            intervals = []
            for verse in VERSES:
                key = f"{CHAPTER}:{verse}"
                matches = [item for item in timestamps if isinstance(item, dict) and item.get("verse_key") == key]
                if len(matches) != 1:
                    raise RuntimeError(f"Expected exactly one timestamp range for {key}; found {len(matches)}.")
                start_ms, end_ms = matches[0].get("timestamp_from"), matches[0].get("timestamp_to")
                if (not isinstance(start_ms, int) or not isinstance(end_ms, int)
                        or start_ms < 0 or end_ms <= start_ms):
                    raise RuntimeError(f"Invalid timestamp range for {key}: {start_ms!r}..{end_ms!r}")
                intervals.append((start_ms / 1000.0, end_ms / 1000.0))
            if any(intervals[i][0] < intervals[i - 1][1] for i in range(1, len(intervals))):
                raise RuntimeError("Ayah timestamps overlap or are out of order; refusing to cut or reorder recitation.")

            with session.get(audio_url, stream=True, timeout=(20, 120)) as response:
                response.raise_for_status()
                total = 0
                with chapter_path.open("wb") as output:
                    for chunk in response.iter_content(1024 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > 250 * 1024 * 1024:
                            raise RuntimeError("Chapter audio exceeded the 250 MiB safety limit.")
                        output.write(chunk)
            if not chapter_path.is_file() or chapter_path.stat().st_size < 1024:
                raise RuntimeError("Downloaded chapter audio is empty or incomplete.")

        filters, labels = [], []
        for index, (start, end) in enumerate(intervals):
            label = f"v{index}"
            labels.append(f"[{label}]")
            filters.append(f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[{label}]")
        filters.append("".join(labels) + f"concat=n={len(labels)}:v=0:a=1[out]")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-y", "-i", str(chapter_path),
            "-filter_complex", ";".join(filters), "-map", "[out]",
            "-c:a", "libmp3lame", "-q:a", "2", str(OUTPUT),
        ], check=True)
        duration = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(OUTPUT),
        ], text=True).strip())
        if not (0 < duration <= 90):
            raise RuntimeError(f"Listening preview duration outside safe range: {duration:.2f}s.")
        report = {
            "status": "private_listening_review_only",
            "reciter": reciter.get("name"),
            "chapter_reciter_id": reciter["id"],
            "style": field_name(reciter.get("style")),
            "qirat": field_name(reciter.get("qirat")),
            "surah": CHAPTER,
            "verses": list(VERSES),
            "ayah_timestamps_ms": [
                {"verse_key": f"{CHAPTER}:{verse}", "start": round(start * 1000), "end": round(end * 1000)}
                for verse, (start, end) in zip(VERSES, intervals)
            ],
            "duration_seconds": round(duration, 3),
            "audio_source": "Quran Foundation Content API",
            "required_attribution": "Recitation: Yasser Al-Dosari | Audio: Quran Foundation",
            "production_approved": False,
            "telegram_sent": False,
            "tiktok_published": False,
        }
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        chapter_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
