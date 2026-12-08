"""Create a diverse, review-only Quran passage batch from the full joined corpus.

This stage selects complete contiguous ayah ranges from different surahs and
carries exact source strings/audio archive members forward. It does NOT approve
religious text, translations, recordings, backgrounds, or publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


def _ordered_surahs(joined: dict[str, Any]) -> list[int]:
    keys = joined.get("verses")
    if not isinstance(keys, dict):
        raise ValueError("Joined catalog must contain a verses object.")
    surahs = sorted({int(key.split(":")[0]) for key in keys}, key=int)
    if not surahs or any(not 1 <= number <= 114 for number in surahs):
        raise ValueError("Joined catalog has no valid Quran surah keys.")
    return surahs


def build_review_batch(
    joined: dict[str, Any],
    count: int = 5,
    verses_per_passage: int | None = None,
    seed: str = "quran-review-batch",
    excluded_surahs: Iterable[int] = (),
    used_ayah_references: Iterable[str] = (),
    only_surahs: Iterable[int] | None = None,
    sequential_unused: bool = True,
    used_surahs: Iterable[int] | None = None,
    deferred_ayah_references: Iterable[str] = (),
    prefer_fresh_surahs: bool = False,
) -> dict[str, Any]:
    if joined.get("rendering_allowed") is not False:
        raise ValueError("Input catalog must remain blocked from rendering.")
    if joined.get("status") != "complete_join_candidate_requires_human_review_and_recording_approval":
        raise ValueError("Input must be the complete joined review candidate catalog.")
    if count < 1 or (verses_per_passage is not None and verses_per_passage < 1):
        raise ValueError("count and optional verses_per_passage must be positive.")
    corpus = joined.get("verses")
    if not isinstance(corpus, dict) or len(corpus) != joined.get("expected_verse_count"):
        raise ValueError("Joined corpus is incomplete or its verse count does not match.")
    excluded = {int(number) for number in excluded_surahs}
    if any(not 1 <= number <= 114 for number in excluded):
        raise ValueError("Excluded surah numbers must be between 1 and 114.")
    catalog_surahs = _ordered_surahs(joined)
    if only_surahs is not None:
        requested_surahs = list(dict.fromkeys(int(number) for number in only_surahs))
        if not requested_surahs or any(not 1 <= number <= 114 for number in requested_surahs):
            raise ValueError("Only-surah selection must contain valid Quran surah numbers.")
        missing = [number for number in requested_surahs if number not in catalog_surahs]
        if missing:
            raise ValueError(f"Requested surahs are missing from the joined catalog: {missing}")
        surahs = [number for number in requested_surahs if number not in excluded]
    else:
        already_used = {int(number) for number in (used_surahs or ())}
        if any(not 1 <= number <= 114 for number in already_used):
            raise ValueError("Used surah numbers must be between 1 and 114.")
        surahs = [number for number in catalog_surahs if number not in excluded and number not in already_used]
    if not surahs:
        raise ValueError("No eligible surahs remain after the requested inclusion/exclusion rules.")
    if count > len(surahs):
        raise ValueError(f"Cannot select {count} distinct surahs from {len(surahs)} available.")

    # Spread choices across the Quran instead of repeatedly selecting one short
    # opening passage. A stable hash makes the same seed reproducible.
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    offset = int.from_bytes(digest[:8], "big") % len(surahs)
    ordered = surahs[offset:] + surahs[:offset]
    slots = sorted({min(len(ordered)-1, (i * len(ordered)) // count) for i in range(count)})
    passages = []
    used_refs = {str(reference) for reference in used_ayah_references}
    deferred_refs = {str(reference) for reference in deferred_ayah_references}
    for reference in deferred_refs:
        parts = reference.split(":")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit() or not (1 <= int(parts[0]) <= 114 and int(parts[1]) >= 1):
            raise ValueError(f"Invalid deferred ayah reference: {reference}")

    # Legacy callers may continue a partially delivered surah. Production passes
    # used_surahs, enforcing one delivered video per surah per rotation.
    partial_surahs = []
    for surah in (surahs if used_surahs is None else []):
        available_for_surah = sorted(
            int(key.split(":")[1]) for key in corpus
            if int(key.split(":")[0]) == surah
        )
        used_for_surah = {
            int(reference.split(":")[1]) for reference in used_refs
            if reference.startswith(f"{surah}:")
        }
        if used_for_surah and max(used_for_surah) < available_for_surah[-1]:
            first_unused = next(
                (ayah for ayah in available_for_surah if ayah not in used_for_surah),
                None,
            )
            if first_unused is not None and available_for_surah[
                available_for_surah.index(first_unused):
            ] == list(range(first_unused, available_for_surah[-1] + 1)):
                partial_surahs.append(surah)
    partial_surahs.sort(
        key=lambda number: max(
            int(reference.split(":")[1]) for reference in used_refs
            if reference.startswith(f"{number}:")
        ),
        reverse=True,
    )
    if prefer_fresh_surahs:
        # In production fallback, exhaust untouched surahs before continuing
        # an older partial surah. This prevents repeated appearances of one
        # surah while other never-used surahs remain available.
        fresh_surahs = [
            number for number in ordered
            if not any(reference.startswith(f"{number}:") for reference in used_refs)
        ]
        selected_surahs = fresh_surahs[:count]
        for number in partial_surahs:
            if number not in selected_surahs and len(selected_surahs) < count:
                selected_surahs.append(number)
    else:
        selected_surahs = partial_surahs[:count]
        for number in [ordered[i] for i in slots]:
            if number not in selected_surahs and len(selected_surahs) < count:
                selected_surahs.append(number)

    for index, surah in enumerate(selected_surahs, start=1):
        available = sorted(
            int(key.split(":")[1])
            for key in corpus
            if int(key.split(":")[0]) == surah
        )
        # Production mode supplies the entire remaining contiguous suffix;
        # audio preparation chooses the longest contiguous whole-ayah prefix up to 45 seconds.
        # The optional fixed-size argument is retained only for legacy unit tests.
        window_size = verses_per_passage
        if window_size is None:
            starts = [
                i for i, ayah in enumerate(available)
                if available[i:] == list(range(ayah, available[-1] + 1))
                and not any(f"{surah}:{n}" in (used_refs | deferred_refs) for n in available[i:])
            ]
            if not starts:
                raise ValueError(f"Surah {surah} has no unused contiguous ayah suffix.")
            # Stable per-seed variation: choose among every unused contiguous
            # suffix, rather than always starting at the first unused ayah.
            if sequential_unused:
                start_index = starts[0]
            else:
                local_digest = hashlib.sha256(f"{seed}:{surah}:start".encode("utf-8")).digest()
                start_index = starts[int.from_bytes(local_digest[:4], "big") % len(starts)]
            numbers = available[start_index:]
        else:
            if len(available) < window_size:
                raise ValueError(f"Surah {surah} has fewer than {window_size} catalogued verses.")
            windows = [available[i:i + window_size] for i in range(len(available) - window_size + 1)
                       if available[i:i + window_size] == list(range(available[i], available[i] + window_size))
                       and not any(f"{surah}:{ayah}" in (used_refs | deferred_refs) for ayah in available[i:i + window_size])]
            if not windows:
                raise ValueError(f"Surah {surah} has no unused contiguous window of {window_size} verses.")
            local_digest = hashlib.sha256(f"{seed}:{surah}".encode("utf-8")).digest()
            numbers = windows[int.from_bytes(local_digest[:4], "big") % len(windows)]
        verses = []
        for number in numbers:
            key = f"{surah}:{number}"
            row = corpus.get(key)
            if not isinstance(row, dict):
                raise ValueError(f"Missing joined verse record: {key}")
            arabic = row.get("arabic_uthmani")
            english = row.get("english_saheeh_international")
            audio_member = row.get("audio_archive_member")
            if not all(isinstance(v, str) and v.strip() for v in (arabic, english, audio_member)):
                raise ValueError(f"Incomplete Arabic/translation/audio mapping for {key}.")
            verses.append({
                "ayah": number,
                "reference": key,
                "arabic_uthmani": arabic,
                "english_saheeh_international": english,
                "official_audio_archive_member": audio_member,
            })
        passages.append({
            "candidate_id": f"quran_s{surah:03d}_{numbers[0]:03d}_{numbers[-1]:03d}",
            "surah_number": surah,
            "verse_numbers": numbers,
            "verses": verses,
            "status": "candidate_requires_human_review",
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

    if len({item["surah_number"] for item in passages}) != count:
        raise ValueError("Batch must contain distinct surahs.")
    return {
        "schema_version": 1,
        "batch_status": "review_candidates_only",
        "seed": seed,
        "candidate_count": len(passages),
        "distinct_surah_count": len({item["surah_number"] for item in passages}),
        "verses_per_passage": verses_per_passage,
        "passage_selection": ("first_unused_contiguous_suffix_then_40_second_duration_limit" if sequential_unused else "seed_varied_unused_contiguous_suffix_then_40_second_duration_limit") if verses_per_passage is None else "legacy_fixed_count",
        "source_catalog_status": joined["status"],
        "rendering_allowed": False,
        "auto_publish": False,
        "telegram_delivery": False,
        "note": "These are diverse source candidates, not approved videos. Exact Quran wording, translation reuse rights, recording, and visual asset must pass review before rendering.",
        "passages": passages,
    }


def most_recent_delivered_surah(history: dict[str, Any]) -> int | None:
    """Return the last successfully delivered surah, if delivery history exists."""
    deliveries = history.get("deliveries", [])
    if not isinstance(deliveries, list):
        raise ValueError("Delivery history deliveries must be a list.")
    if not deliveries:
        return None
    latest = deliveries[-1]
    if not isinstance(latest, dict):
        raise ValueError("Latest delivery history entry must be an object.")
    value = latest.get("surah_number")
    if value is None:
        return None
    try:
        surah = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latest delivery history surah_number must be an integer.") from exc
    if not 1 <= surah <= 114:
        raise ValueError("Latest delivery history surah_number must be between 1 and 114.")
    return surah



def eligible_rotation_fallback_surahs(
    joined: dict[str, Any],
    used_ayah_references: Iterable[str],
    deferred_ayah_references: Iterable[str] = (),
    excluded_surahs: Iterable[int] = (),
    latest_delivered_surah: int | None = None,
) -> list[int]:
    """Return surahs with an unused contiguous suffix for a safe rotation fallback.

    Used surahs are eligible only when their next complete contiguous suffix
    remains available. Fully consumed surahs and the most recently delivered
    surah are excluded; no previously delivered ayah is selected again.
    """
    corpus = joined.get("verses")
    if not isinstance(corpus, dict):
        raise ValueError("Joined catalog must contain a verses object.")
    used_refs = {str(item) for item in used_ayah_references}
    deferred_refs = {str(item) for item in deferred_ayah_references}
    excluded = {int(item) for item in excluded_surahs}
    if latest_delivered_surah is not None:
        excluded.add(int(latest_delivered_surah))

    partial: list[tuple[int, int]] = []
    fresh: list[int] = []
    for surah in _ordered_surahs(joined):
        if surah in excluded:
            continue
        available = sorted(
            int(key.split(":")[1])
            for key in corpus
            if int(key.split(":")[0]) == surah
        )
        has_unused_suffix = any(
            available[index:] == list(range(ayah, available[-1] + 1))
            and not any(
                f"{surah}:{number}" in (used_refs | deferred_refs)
                for number in available[index:]
            )
            for index, ayah in enumerate(available)
        )
        if not has_unused_suffix:
            continue
        used_for_surah = [
            int(reference.split(":")[1])
            for reference in used_refs
            if reference.startswith(f"{surah}:")
        ]
        if used_for_surah:
            partial.append((max(used_for_surah), surah))
        else:
            fresh.append(surah)

    # Continue the most recently progressed eligible surahs first, then use
    # untouched surahs. The caller still applies its deterministic batch spread.
    partial.sort(key=lambda item: item[0], reverse=True)
    return [surah for _, surah in partial] + fresh


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a multi-surah Quran review candidate batch.")
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("output/quran_review_batch.json"))
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--verses-per-passage", type=int, default=None)
    parser.add_argument("--seed", default="quran-review-batch")
    parser.add_argument("--exclude-surah", type=int, action="append", default=[])
    parser.add_argument("--only-surah", type=int, action="append", default=None, help="Restrict candidates to the specified surah(s).")
    parser.add_argument("--seeded-unused", action="store_true", help="Legacy option: choose a seeded random unused suffix instead of the first unused ayah.")
    parser.add_argument("--history", type=Path, help="JSON delivery history of previously delivered ayah references.")
    parser.add_argument("--reciter", choices=("maher", "yasser"), default="maher",
                        help="Use the selected reciter's independent Quran delivery history.")
    parser.add_argument("--deferred-ayahs", type=Path, help="JSON ledger of complete ayahs deferred for exceeding the hard duration ceiling.")
    args = parser.parse_args()
    joined = json.loads(args.catalog.read_text(encoding="utf-8"))
    history = json.loads(args.history.read_text(encoding="utf-8")) if args.history and args.history.exists() else {}
    from record_quran_delivery import MAHER, YASSER, get_reciter_ayah_references
    selected_reciter = YASSER if args.reciter == "yasser" else MAHER
    deliveries = history.get("deliveries", [])
    if not isinstance(deliveries, list):
        raise ValueError("Delivery history deliveries must be a list.")
    reciter_deliveries = [
        item for item in deliveries
        if isinstance(item, dict) and (item.get("selected_reciter") or MAHER) == selected_reciter
    ]
    reciter_history = {**history, "deliveries": reciter_deliveries}
    used_refs = get_reciter_ayah_references(history, selected_reciter)
    deferred_data = json.loads(args.deferred_ayahs.read_text(encoding="utf-8")) if args.deferred_ayahs and args.deferred_ayahs.exists() else {"ayah_references": []}
    reciter_deferred = deferred_data.get("reciter_ayah_references")
    if isinstance(reciter_deferred, dict):
        deferred_refs = reciter_deferred.get(selected_reciter, [])
    elif isinstance(deferred_data.get("items"), list):
        deferred_refs = [
            item["reference"] for item in deferred_data["items"]
            if isinstance(item, dict) and (item.get("selected_reciter") or MAHER) == selected_reciter
            and isinstance(item.get("reference"), str)
        ]
    else:
        deferred_refs = deferred_data.get("ayah_references", []) if selected_reciter == MAHER else []
    if not isinstance(deferred_refs, list) or not all(isinstance(item, str) for item in deferred_refs):
        raise ValueError("Deferred ayah ledger ayah_references must be a list of strings.")
    if not isinstance(used_refs, list) or not all(isinstance(item, str) for item in used_refs):
        raise ValueError("Delivery history ayah_references must be a list of strings.")
    excluded_surahs = list(args.exclude_surah)
    used_surahs = None
    prefer_fresh_surahs = False
    if args.only_surah is None:
        requested_count = args.count
        deliveries = reciter_deliveries
        used_surahs = {
            int(item["surah_number"]) for item in deliveries
            if isinstance(item, dict) and item.get("surah_number") is not None
        }
        eligible = [number for number in _ordered_surahs(joined) if number not in set(excluded_surahs)]
        remaining = [number for number in eligible if number not in used_surahs]
        latest = most_recent_delivered_surah(reciter_history)

        # Do not let the final unused surah block the whole slot when its first
        # ayah cannot fit the duration ceiling. Build a fallback pool from
        # previously used surahs that still have an untouched contiguous suffix.
        # This never repeats an ayah and excludes the immediately previous surah.
        if len(remaining) < requested_count:
            fallback_surahs = eligible_rotation_fallback_surahs(
                joined,
                used_refs,
                deferred_refs,
                excluded_surahs,
                latest_delivered_surah=latest,
            )
            if fallback_surahs:
                args.only_surah = fallback_surahs
                used_surahs = None
                prefer_fresh_surahs = True
                args.count = min(requested_count, len(fallback_surahs))
                print(
                    "Rotation fallback: "
                    f"{len(remaining)} unused surah(s), "
                    f"{len(fallback_surahs)} safe contiguous-suffix candidate(s); "
                    "previously delivered ayahs remain excluded."
                )
            else:
                args.count = min(requested_count, len(remaining))
    result = build_review_batch(
        joined, args.count, args.verses_per_passage, args.seed, excluded_surahs,
        used_refs, args.only_surah, not args.seeded_unused, used_surahs,
        deferred_refs, prefer_fresh_surahs=prefer_fresh_surahs
    )
    result["selected_reciter"] = selected_reciter
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Built {result['candidate_count']} review-only passages from {result['distinct_surah_count']} different surahs; no approvals or delivery were triggered.")


if __name__ == "__main__":
    main()
