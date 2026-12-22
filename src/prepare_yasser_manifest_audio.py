#!/usr/bin/env python3
"""Prepare any manifest passage using Yasser Al-Dosari Hafs audio from Quran Foundation.
Downloads one chapter temporarily, extracts manifest verses by timestamp,
deletes the full chapter, and writes a derived review manifest.
"""
from __future__ import annotations

import argparse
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


def norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def cumulative_scene_boundaries(intervals: list[tuple[float, float]]) -> list[float]:
    """Return cumulative cut points for consecutively concatenated verse intervals."""
    boundaries: list[float] = []
    elapsed = 0.0
    for index, (start, end) in enumerate(intervals):
        if start < 0 or end <= start:
            raise ValueError("Verse audio intervals must be valid and increasing.")
        elapsed += end - start
        if index < len(intervals) - 1:
            boundaries.append(round(elapsed, 6))
    return boundaries


def field_name(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("translated_name") or "")
    return str(value or "")


def request_json(session: requests.Session, method: str, url: str, **kwargs) -> dict:
    response = session.request(method, url, timeout=(15, 60), **kwargs)
    if response.status_code == 401:
        raise RuntimeError("Quran Foundation authentication failed (401).")
    if response.status_code == 403:
        raise RuntimeError("Quran Foundation denied content.audio.read (403).")
    if response.status_code == 429:
        raise RuntimeError("Quran Foundation rate limit reached (429).")
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected Quran Foundation JSON response.")
    return data


def resolve_reciter(payload: dict) -> dict:
    items = payload.get("reciters")
    if not isinstance(items, list):
        raise RuntimeError("Chapter-reciter catalog is missing.")
    matches = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = norm(item.get("name", ""))
        style = norm(field_name(item.get("style")))
        qirat = norm(field_name(item.get("qirat")))
        has_name = any(x in name for x in ("yasser", "yasir", "yaser")) and any(
            x in name for x in ("dosari", "dawsari", "dossari", "dosary", "dussary", "dussari")
        )
        if has_name and "murattal" in style and "hafs" in qirat:
            matches.append(item)
    if len(matches) != 1 or not isinstance(matches[0].get("id"), int):
        raise RuntimeError(f"Expected exactly one Yasser Al-Dosari Murattal/Hafs entry; found {len(matches)}.")
    return matches[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-manifest", required=True)
    args = parser.parse_args()

    source_manifest = Path(args.manifest)
    data = json.loads(source_manifest.read_text(encoding="utf-8"))
    source = data.get("source", {})
    verses = data.get("verses", [])
    chapter = source.get("surah_number")
    if not isinstance(chapter, int) or not 1 <= chapter <= 114:
        raise SystemExit("Manifest must specify a valid Quran surah_number.")
    if not isinstance(verses, list) or not verses or any(not isinstance(v, dict) for v in verses):
        raise SystemExit("Manifest must contain a non-empty verses list.")
    numbers = [v.get("number") for v in verses]
    if any(not isinstance(n, int) or n < 1 for n in numbers) or len(set(numbers)) != len(numbers):
        raise SystemExit("Manifest verse numbers must be unique positive integers.")
    if numbers != sorted(numbers):
        raise SystemExit("Manifest verse numbers must be in Quran order.")
    if source.get("verses") != numbers:
        raise SystemExit("Manifest source.verses must exactly match the rendered verse list.")
    if data.get("publishing", {}).get("auto_publish", False):
        raise SystemExit("Auto-publishing must remain disabled.")

    client_id = os.environ.get("QF_CLIENT_ID", "").strip()
    client_secret = os.environ.get("QF_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise SystemExit("Missing QF_CLIENT_ID or QF_CLIENT_SECRET GitHub Actions secrets.")

    work = Path("build/yasser_production_review")
    work.mkdir(parents=True, exist_ok=True)
    chapter_path = work / "temporary_full_chapter.mp3"
    first_verse, last_verse = numbers[0], numbers[-1]
    output_audio = Path(
        f"build/audio/yasser_al_dosari_surah_{chapter}_verses_{first_verse}_{last_verse}.mp3"
    )
    output_audio.parent.mkdir(parents=True, exist_ok=True)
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
                raise RuntimeError("OAuth token missing.")
            headers = {"x-auth-token": token, "x-client-id": client_id, "Accept": "application/json"}
            catalog = request_json(session, "GET", f"{API_BASE}/resources/chapter_reciters",
                                   params={"language": "en"}, headers=headers)
            reciter = resolve_reciter(catalog)
            response = request_json(
                session, "GET", f"{API_BASE}/chapter_recitations/{reciter['id']}/{chapter}",
                params={"segments": "true"}, headers=headers,
            )
            audio_file = response.get("audio_file")
            if not isinstance(audio_file, dict):
                raise RuntimeError("Quran Foundation response has no audio_file.")
            audio_url = audio_file.get("audio_url")
            timestamps = audio_file.get("timestamps")
            if not isinstance(audio_url, str) or urlparse(audio_url).scheme != "https":
                raise RuntimeError("Chapter audio URL is not valid HTTPS.")
            if not isinstance(timestamps, list):
                raise RuntimeError("Quran Foundation verse timestamps are missing.")
            intervals = []
            for verse in numbers:
                key = f"{chapter}:{verse}"
                matches = [x for x in timestamps if isinstance(x, dict) and x.get("verse_key") == key]
                if len(matches) != 1:
                    raise RuntimeError(f"Expected one timestamp interval for {key}; got {len(matches)}.")
                start, end = matches[0].get("timestamp_from"), matches[0].get("timestamp_to")
                if not isinstance(start, int) or not isinstance(end, int) or start < 0 or end <= start:
                    raise RuntimeError(f"Invalid timestamps for {key}.")
                intervals.append((start / 1000.0, end / 1000.0))
            with session.get(audio_url, stream=True, timeout=(20, 120)) as response_audio:
                response_audio.raise_for_status()
                total = 0
                with chapter_path.open("wb") as target:
                    for chunk in response_audio.iter_content(1024 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > 250 * 1024 * 1024:
                            raise RuntimeError("Full chapter exceeds the 250 MiB safety limit.")
                        target.write(chunk)
            if not chapter_path.is_file() or chapter_path.stat().st_size < 1024:
                raise RuntimeError("Downloaded chapter audio is empty or incomplete.")

        filters = []
        labels = []
        durations = {}
        for index, (start, end) in enumerate(intervals):
            label = f"v{index}"
            labels.append(f"[{label}]")
            filters.append(f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[{label}]")
            durations[str(numbers[index])] = round(end - start, 6)
        filters.append("".join(labels) + f"concat=n={len(labels)}:v=0:a=1[out]")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-y", "-i", str(chapter_path),
            "-filter_complex", ";".join(filters), "-map", "[out]",
            "-c:a", "libmp3lame", "-q:a", "2", str(output_audio),
        ], check=True)
    finally:
        chapter_path.unlink(missing_ok=True)

    audio = data.setdefault("audio", {})
    audio.update({
        "selected_reciter": "Yasser Al-Dosari",
        "recitation": "Hafs",
        "production_audio_file": str(output_audio),
        "processed_verse_durations_seconds": durations,
        # Clips are concatenated directly in one FFmpeg filter graph.
        "scene_boundaries_seconds": cumulative_scene_boundaries(intervals),
        "inter_verse_silence_seconds": 0.0,
        "exact_recording_user_reviewed": False,
        "approved_for_first_test_video": False,
        "preview_only": True,
        "rights_verified": True,
        "public_reciter_attribution": True,
        "audio_provider_attribution": "Quran Foundation",
        "license_research_candidates": [{
            "reciter": "Yasser Al-Dosari",
            "source": "Quran Foundation Content API",
            "source_url": "https://api-docs.quran.foundation/docs/tutorials/faq/",
            "terms_url": "https://api-docs.quran.com/legal/developer-terms/",
            "status": "approved_quran_foundation_developer_terms_social_video",
            "exact_recording_user_reviewed": False,
            "permission_summary": "Quran Foundation's published Developer Terms FAQ permits using Quran Foundation Content in social-media videos when Quran Foundation is credited in the video, caption, description, or accessible credits; the reciter must also be credited. This manifest remains preview_only and is not production-approved. Raw audio is not redistributed or rehosted; the temporary full-chapter download is deleted after processing, and the review artifact is retained for 7 days."
        }]
    })
    caption = data.setdefault("caption", {})
    caption["mention_reciter"] = True
    credit_ar = "التلاوة: ياسر الدوسري | مصدر الصوت: Quran Foundation"
    credit_en = "Recitation: Yasser Al-Dosari | Audio: Quran Foundation"
    verse_lines_ar = [f"{v['number']}. {v['arabic']}" for v in verses]
    verse_lines_en = [f"{v['number']}. {v['english']}" for v in verses]
    surah_ar = source.get("surah_name_ar") or "القرآن الكريم"
    surah_en = source.get("surah_name_en") or f"Surah {chapter}"
    verse_label_ar = f"الآيات {first_verse}–{last_verse}" if len(numbers) > 1 else f"الآية {first_verse}"
    verse_label_en = f"Verses {first_verse}–{last_verse}" if len(numbers) > 1 else f"Verse {first_verse}"
    caption["arabic"] = (
        f"سورة {surah_ar} | {verse_label_ar}\n"
        + "\n".join(verse_lines_ar) + "\n" + credit_ar
    )
    caption["english"] = (
        f"{surah_en} | {verse_label_en}\n"
        + "\n".join(verse_lines_en) + "\n" + credit_en
    )
    caption["hashtags_ar"] = ["#القرآن_الكريم", "#تلاوة_خاشعة", "#آيات_قرآنية"]
    caption["hashtags_en"] = ["#Quran", "#QuranRecitation"]
    caption["hashtags_fr"] = []
    caption["hashtags_tr"] = []
    caption["hashtags_id"] = []

    output_manifest = Path(args.output_manifest)
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    output_manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    duration = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(output_audio)
    ], text=True).strip()
    print(f"Yasser per-verse source timing (seconds): {json.dumps(durations, sort_keys=True)}")
    print(f"Prepared Yasser Al-Dosari Hafs review audio: {duration}s")
    print(f"Derived manifest: {output_manifest}")
    print("Full chapter source deleted; production remains isolated pending user video review.")


if __name__ == "__main__":
    main()
