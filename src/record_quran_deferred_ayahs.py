"""Persist complete Yasser passages deferred only by Telegram's upload-size limit."""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

TELEGRAM_MAX_VIDEO_BYTES = 50 * 1024 * 1024
DEFERRED_STATUS = "deferred_yasser_telegram_size_limit"


def record_deferred_ayahs(
    preview_report: dict[str, Any],
    ledger: dict[str, Any],
    *,
    deferred_on: str | None = None,
) -> tuple[dict[str, Any], int]:
    if not isinstance(preview_report, dict):
        raise ValueError("Preview report must be an object.")
    if preview_report.get("telegram_delivery") is not False or preview_report.get("auto_publish") is not False:
        raise ValueError("Only review-only preview reports can update the deferred ledger.")
    if not isinstance(ledger, dict) or ledger.get("schema_version") != 1:
        raise ValueError("Deferred ayah ledger must use schema version 1.")
    references = ledger.get("ayah_references", [])
    items = ledger.get("items", [])
    if (not isinstance(references, list) or not all(isinstance(x, str) for x in references)
            or not isinstance(items, list)):
        raise ValueError("Deferred ayah ledger has an invalid references/items collection.")

    known = set(references)
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("reference"), str):
            known.add(item["reference"])
    added = []
    day = deferred_on or date.today().isoformat()
    try:
        date.fromisoformat(day)
    except ValueError as exc:
        raise ValueError("deferred_on must be an ISO calendar date.") from exc

    candidates = preview_report.get("deferred_candidates", [])
    if not isinstance(candidates, list):
        raise ValueError("Preview report deferred_candidates must be a list.")
    for candidate in candidates:
        if not isinstance(candidate, dict) or candidate.get("status") != DEFERRED_STATUS:
            continue
        if candidate.get("selected_reciter") != "Yasser Al-Dosari":
            raise ValueError("Telegram-size semantic deferrals must belong to Yasser.")
        boundary_id = candidate.get("semantic_boundary_id")
        if not isinstance(boundary_id, str) or not boundary_id.strip():
            raise ValueError("A deferred Yasser passage must carry its reviewed semantic boundary ID.")
        if candidate.get("semantic_boundary_manifest_version") != 1:
            raise ValueError("A deferred Yasser passage must use semantic manifest version 1.")
        surah = candidate.get("surah_number")
        verses = candidate.get("verses")
        if (isinstance(surah, bool) or not isinstance(surah, int) or not 1 <= surah <= 114
                or not isinstance(verses, list) or len(verses) < 2
                or any(isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in verses)
                or verses != list(range(verses[0], verses[0] + len(verses)))):
            raise ValueError("A deferred semantic passage must contain a contiguous range of complete ayahs.")
        reason = candidate.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A Telegram-size deferral must include its reason.")
        for ayah in verses:
            reference = f"{surah}:{ayah}"
            if reference in known:
                continue
            added.append({
                "reference": reference,
                "surah_number": surah,
                "ayah_number": ayah,
                "status": DEFERRED_STATUS,
                "deferred_on": day,
                "reason": reason,
                "candidate_id": candidate.get("candidate_id"),
                "semantic_boundary_id": boundary_id,
                "semantic_boundary_manifest_version": 1,
                "maximum_allowed_bytes": TELEGRAM_MAX_VIDEO_BYTES,
            })
            known.add(reference)

    if added:
        ledger["ayah_references"] = list(references) + [item["reference"] for item in added]
        ledger["items"] = items + added
    ledger.setdefault(
        "description",
        "Explicitly deferred complete Quran ayahs; deferred references are not marked as delivered.",
    )
    return ledger, len(added)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    if not args.report.is_file():
        print("No preview report exists; no Telegram-size deferrals to persist.")
        return
    report = json.loads(args.report.read_text(encoding="utf-8"))
    ledger = json.loads(args.ledger.read_text(encoding="utf-8")) if args.ledger.is_file() else {
        "schema_version": 1, "description": "Explicitly deferred complete Quran ayahs.",
        "ayah_references": [], "items": [],
    }
    updated, added = record_deferred_ayahs(report, ledger)
    if added:
        args.ledger.parent.mkdir(parents=True, exist_ok=True)
        args.ledger.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Persisted {added} new complete Yasser ayah deferral(s); existing entries were preserved.")


if __name__ == "__main__":
    main()
