"""Record only the exact ayahs included in a Telegram-confirmed Quran video."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

MAHER = "Maher Al-Muaiqly"
YASSER = "Yasser Al-Dosari"
RECITERS = {MAHER, YASSER}
EMPTY = {"schema_version": 1, "ayah_references": [], "reciter_ayah_references": {MAHER: [], YASSER: []}, "deliveries": []}


def get_reciter_ayah_references(history: dict, selected_reciter: str) -> list[str]:
    """Read the independent ledger, treating pre-reciter deliveries as Maher."""
    if selected_reciter not in RECITERS:
        raise ValueError(f"Unsupported Quran reciter: {selected_reciter}")
    deliveries = history.get("deliveries", [])
    if not isinstance(deliveries, list):
        raise ValueError("Quran delivery history deliveries must be a list.")
    mapping = history.get("reciter_ayah_references", {})
    if not isinstance(mapping, dict):
        raise ValueError("Quran reciter history must be an object.")
    explicit = mapping.get(selected_reciter, [])
    if not isinstance(explicit, list) or not all(isinstance(ref, str) for ref in explicit):
        raise ValueError(f"Quran reciter history for {selected_reciter} is malformed.")
    refs = list(dict.fromkeys(explicit))
    for delivery in deliveries:
        if not isinstance(delivery, dict):
            raise ValueError("Quran delivery history entries must be objects.")
        reciter = delivery.get("selected_reciter") or MAHER
        if reciter == selected_reciter:
            values = delivery.get("ayah_references", [])
            if not isinstance(values, list) or not all(isinstance(ref, str) for ref in values):
                raise ValueError("Quran delivery entry has malformed ayah references.")
            refs.extend(ref for ref in values if ref not in refs)
    if selected_reciter == MAHER and not deliveries and not mapping:
        legacy = history.get("ayah_references", [])
        if not isinstance(legacy, list) or not all(isinstance(ref, str) for ref in legacy):
            raise ValueError("Legacy Quran delivery references are malformed.")
        refs.extend(ref for ref in legacy if ref not in refs)
    return refs


def add_reciter_ayah_references(history: dict, selected_reciter: str, refs: list[str]) -> None:
    """Update the selected reciter ledger and retain the legacy union."""
    if selected_reciter not in RECITERS:
        raise ValueError(f"Unsupported Quran reciter: {selected_reciter}")
    # Materialize both ledgers from confirmed deliveries before appending,
    # including legacy Maher entries that predate reciter-specific tracking.
    existing = {
        reciter: get_reciter_ayah_references(history, reciter)
        for reciter in RECITERS
    }
    mapping = history.setdefault("reciter_ayah_references", {})
    if not isinstance(mapping, dict):
        raise ValueError("Quran reciter history must be an object.")
    union = history.setdefault("ayah_references", [])
    if not isinstance(union, list):
        raise ValueError("Quran delivery reference ledgers must be lists.")
    for reciter in RECITERS:
        bucket = mapping.setdefault(reciter, [])
        if not isinstance(bucket, list):
            raise ValueError(f"Quran delivery reference ledger for {reciter} must be a list.")
        for ref in existing[reciter]:
            if ref not in bucket:
                bucket.append(ref)
    bucket = mapping[selected_reciter]
    for ref in refs:
        if ref not in bucket:
            bucket.append(ref)
        if ref not in union:
            union.append(ref)


def record_delivery(
    history: dict, passage: dict, selected_verses: list[int],
    selected_reciter: str | None = None,
) -> dict:
    if (
        history.get("schema_version") != 1
        or not isinstance(history.get("ayah_references"), list)
        or not isinstance(history.get("deliveries"), list)
    ):
        raise ValueError("Unsupported or malformed Quran delivery history.")

    source_verses = passage.get("verses", [])
    if not isinstance(source_verses, list) or not source_verses:
        raise ValueError("Source candidate must contain ayahs.")
    source_numbers = [int(v["ayah"]) for v in source_verses]
    if (
        not isinstance(selected_verses, list)
        or not selected_verses
        or any(isinstance(n, bool) or not isinstance(n, int) for n in selected_verses)
        or selected_verses != source_numbers[:len(selected_verses)]
        or selected_verses != list(range(selected_verses[0], selected_verses[0] + len(selected_verses)))
    ):
        raise ValueError("Delivered ayahs must be a non-empty contiguous prefix of the source candidate.")

    selected_set = set(selected_verses)
    refs = [
        str(v.get("reference", ""))
        for v in source_verses
        if int(v["ayah"]) in selected_set
    ]
    if len(refs) != len(selected_verses) or any(not ref or ":" not in ref for ref in refs):
        raise ValueError("Every delivered ayah must have an exact surah:ayah reference.")
    reciter = selected_reciter or MAHER
    if set(refs).intersection(get_reciter_ayah_references(history, reciter)):
        raise ValueError(f"Refusing to record a passage containing ayahs already delivered by {reciter}.")

    add_reciter_ayah_references(history, reciter, refs)
    history["deliveries"].append({
        "candidate_id": passage.get("candidate_id"),
        "surah_number": passage.get("surah_number"),
        "selected_verses": selected_verses,
        "ayah_references": refs,
        "selected_reciter": reciter,
        "delivered_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    return history


def save_history(history: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--audio-report", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    args = parser.parse_args()

    history = json.loads(args.history.read_text(encoding="utf-8")) if args.history.exists() else dict(EMPTY)
    batch = json.loads(args.batch.read_text(encoding="utf-8"))
    report = json.loads(args.audio_report.read_text(encoding="utf-8"))
    matches = [p for p in batch.get("passages", []) if p.get("candidate_id") == args.candidate_id]
    audio_matches = [item for item in report.get("items", []) if item.get("candidate_id") == args.candidate_id]
    if len(matches) != 1 or len(audio_matches) != 1:
        raise SystemExit("Could not identify exactly one delivered candidate and audio report item.")
    audio_item = audio_matches[0]
    if not str(audio_item.get("status", "")).startswith("audio_prepared"):
        raise SystemExit("Cannot record delivery without a prepared audio passage.")
    selected = audio_item.get("selected_verses")
    record_delivery(
        history, matches[0], selected,
        selected_reciter=audio_item.get("selected_reciter", "Maher Al-Muaiqly"),
    )
    save_history(history, args.history)
    print(f"Recorded {len(selected)} actually delivered ayahs in persistent history.")


if __name__ == "__main__":
    main()
