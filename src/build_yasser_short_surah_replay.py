"""Build a review-only batch for Yasser's narrowly scoped short-surah replays."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from reciter_delivery_history import may_replay_for_reciter

# Explicit user-approved allowlist. Counts are cross-checked against the joined
# Quran catalog at runtime; these values guard against incomplete/wrong catalogs.
YASSER_SHORT_SURAH_REPLAY_ALLOWLIST = {
    97: ("Al-Qadr", 5),
    99: ("Az-Zalzalah", 8),
    101: ("Al-Qari'ah", 11),
    103: ("Al-Asr", 3),
    105: ("Al-Fil", 5),
    106: ("Quraysh", 4),
    108: ("Al-Kawthar", 3),
    109: ("Al-Kafirun", 6),
    110: ("An-Nasr", 3),
    111: ("Al-Masad", 5),
    112: ("Al-Ikhlas", 4),
    113: ("Al-Falaq", 5),
    114: ("An-Nas", 6),
}
REPLAY_MODE = "yasser_short_surah_full_replay"
REPLAY_ALLOWLIST_VERSION = 1


def _catalog_verses(joined: dict[str, Any], surah: int) -> list[dict[str, Any]]:
    corpus = joined.get("verses")
    if not isinstance(corpus, dict):
        raise ValueError("Joined Quran catalog must contain a verses object.")
    rows: dict[int, dict[str, Any]] = {}
    for key, row in corpus.items():
        if not isinstance(key, str) or not isinstance(row, dict):
            raise ValueError("Joined Quran catalog contains a malformed verse row.")
        parts = key.split(":")
        if len(parts) != 2 or not all(part.isdigit() for part in parts):
            raise ValueError(f"Invalid joined Quran verse key: {key!r}")
        chapter, ayah = map(int, parts)
        if chapter != surah:
            continue
        if ayah in rows:
            raise ValueError(f"Duplicate joined Quran verse key: {key}")
        # The joined catalog keys are the canonical references; its row values
        # intentionally do not duplicate the surah:ayah key.
        rows[ayah] = {**row, "reference": key}
    if not rows:
        raise ValueError(f"Surah {surah} is missing from the joined Quran catalog.")
    expected_count = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[surah][1]
    numbers = sorted(rows)
    if numbers != list(range(1, expected_count + 1)):
        raise ValueError(
            f"Surah {surah} catalog must contain exactly ayahs 1-{expected_count}; "
            f"found {numbers[:3]}...{numbers[-3:]} ({len(numbers)} ayahs)."
        )
    return [rows[number] for number in numbers]


def build_yasser_short_surah_replay_batch(
    joined: dict[str, Any],
    history: dict[str, Any],
    deferred_ayah_references: Iterable[str] = (),
    *,
    count: int = 1,
) -> dict[str, Any]:
    """Select complete untouched-by-Yasser surahs; Maher history is replayable."""
    if joined.get("rendering_allowed") is not False:
        raise ValueError("Joined catalog must remain blocked from rendering.")
    if joined.get("status") != "complete_join_candidate_requires_human_review_and_recording_approval":
        raise ValueError("Input must be the complete joined review candidate catalog.")
    corpus = joined.get("verses")
    if not isinstance(corpus, dict) or len(corpus) != joined.get("expected_verse_count"):
        raise ValueError("Joined Quran catalog is incomplete or has a mismatched verse count.")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer.")
    raw_deferred = list(deferred_ayah_references)
    if any(
        not isinstance(reference, str)
        or len(reference.split(":")) != 2
        or not all(part.isdigit() for part in reference.split(":"))
        for reference in raw_deferred
    ):
        raise ValueError("Deferred ayah references must be numeric surah:ayah strings.")
    deferred = set(raw_deferred)
    if history.get("schema_version") != 1:
        raise ValueError("Quran delivery history schema version is unsupported.")

    eligible: list[tuple[int, list[dict[str, Any]]]] = []
    blocked: dict[str, str] = {}
    for surah, (surah_name, expected_count) in YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.items():
        verses = _catalog_verses(joined, surah)
        refs = [str(row.get("reference", "")) for row in verses]
        expected_refs = [f"{surah}:{number}" for number in range(1, expected_count + 1)]
        if refs != expected_refs:
            raise ValueError(f"Surah {surah} joined verse references do not match its canonical sequence.")
        if any(reference in deferred for reference in expected_refs):
            blocked[str(surah)] = "contains_deferred_ayah"
            continue
        if not may_replay_for_reciter(
            history, expected_refs, "Yasser Al-Dosari",
            allow_other_reciter_replay=True,
        ):
            blocked[str(surah)] = "already_delivered_by_yasser_or_unknown_history"
            continue
        eligible.append((surah, verses))

    if not eligible:
        raise ValueError("No eligible complete Yasser short-surah replays remain.")
    selected = eligible[:count]
    passages = []
    for surah, verses in selected:
        surah_name, expected_count = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[surah]
        numbers = list(range(1, expected_count + 1))
        output_verses = []
        for number, row in zip(numbers, verses):
            arabic = row.get("arabic_uthmani")
            english = row.get("english_saheeh_international")
            audio_member = row.get("audio_archive_member")
            if not all(isinstance(value, str) and value.strip()
                       for value in (arabic, english, audio_member)):
                raise ValueError(f"Joined Quran text/translation/audio mapping is incomplete for {surah}:{number}.")
            output_verses.append({
                "ayah": number,
                "reference": f"{surah}:{number}",
                "arabic_uthmani": arabic,
                "english_saheeh_international": english,
                "official_audio_archive_member": audio_member,
            })
        passages.append({
            "candidate_id": f"yasser_short_replay_s{surah:03d}_v{REPLAY_ALLOWLIST_VERSION}",
            "surah_number": surah,
            "surah_name_en": surah_name,
            "verse_numbers": numbers,
            "expected_ayah_count": expected_count,
            "verses": output_verses,
            "replay_mode": REPLAY_MODE,
            "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
            "selected_reciter": "Yasser Al-Dosari",
            "status": "candidate_requires_audio_and_visual_review",
            "approval": {
                "arabic_text_reviewed": False,
                "translation_rights_confirmed": False,
                "exact_recitation_listened_to": False,
                "recording_reuse_approved": False,
                "background_licensed_and_user_approved": False,
                "ready_to_render": False,
                "ready_to_publish": False,
            },
        })
    return {
        "schema_version": 1,
        "batch_status": "review_candidates_only",
        "batch_mode": REPLAY_MODE,
        "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
        "candidate_count": len(passages),
        "distinct_surah_count": len(passages),
        "selected_reciter": "Yasser Al-Dosari",
        "recitation": "Hafs",
        "passages": passages,
        "blocked_surahs": blocked,
        "source_catalog_status": joined["status"],
        "rendering_allowed": False,
        "telegram_delivery": False,
        "auto_publish": False,
        "manual_review_required": True,
        "note": "Complete-surah replay candidates only; no audio rendering, Telegram delivery, or publishing is authorized by this batch.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build one or more complete, review-only Yasser short-surah replay candidates."
    )
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--history", type=Path, default=Path("data/quran_delivery_history.json"))
    parser.add_argument("--deferred-ayahs", type=Path, default=Path("data/quran_deferred_ayahs.json"))
    parser.add_argument("--output", type=Path, default=Path("output/yasser_short_surah_replay_batch.json"))
    parser.add_argument("--count", type=int, default=1)
    args = parser.parse_args()
    joined = json.loads(args.catalog.read_text(encoding="utf-8"))
    history = json.loads(args.history.read_text(encoding="utf-8")) if args.history.is_file() else {
        "schema_version": 1, "ayah_references": [], "deliveries": [],
    }
    deferred_data = json.loads(args.deferred_ayahs.read_text(encoding="utf-8")) if args.deferred_ayahs.is_file() else {
        "schema_version": 1, "ayah_references": [], "items": [],
    }
    deferred_refs = deferred_data.get("ayah_references", [])
    result = build_yasser_short_surah_replay_batch(
        joined, history, deferred_refs, count=args.count,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "candidate_count": result["candidate_count"],
        "surahs": [item["surah_number"] for item in result["passages"]],
        "telegram_delivery": result["telegram_delivery"],
        "auto_publish": result["auto_publish"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
