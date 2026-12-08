#!/usr/bin/env python3
"""Audit semantic passage coverage for all 114 Quran surahs.

This tool does not approve or select passages. It validates a complete sourced
passage map and reports where its next passage aligns with delivery history.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SURAH_TOTAL = 114


class AuditError(ValueError):
    pass


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuditError(f"Cannot read {path}: {exc}") from exc


def refs_from_ledger(data: Any, field: str) -> set[str]:
    if not isinstance(data, dict):
        raise AuditError(f"{field} ledger must be a JSON object")
    refs = data.get("ayah_references")
    if not isinstance(refs, list) or any(not isinstance(x, str) for x in refs):
        raise AuditError(f"{field}.ayah_references must be a list of verse keys")
    if len(refs) != len(set(refs)):
        raise AuditError(f"{field} ledger contains duplicate verse keys")
    return set(refs)


def parse_ref(ref: str) -> tuple[int, int]:
    try:
        left, right = ref.split(":", 1)
        surah, ayah = int(left), int(right)
    except (ValueError, AttributeError) as exc:
        raise AuditError(f"Invalid verse key: {ref!r}") from exc
    if not (1 <= surah <= SURAH_TOTAL and ayah >= 1):
        raise AuditError(f"Out-of-range verse key: {ref!r}")
    return surah, ayah


def validate_source(source: Any) -> dict[int, dict[str, Any]]:
    if not isinstance(source, dict) or source.get("schema_version") != 1:
        raise AuditError("Source must be a schema_version 1 object")
    meta = source.get("source")
    if not isinstance(meta, dict) or not all(
        isinstance(meta.get(k), str) and meta[k].strip()
        for k in ("title", "url", "edition", "retrieved_at")
    ):
        raise AuditError("Pinned source title, URL, edition and retrieval date are required")
    rows = source.get("surahs")
    if not isinstance(rows, list):
        raise AuditError("source.surahs must be a list")

    by_surah: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise AuditError("Each surah row must be an object")
        number, count = row.get("surah_number"), row.get("ayah_count")
        if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= 114:
            raise AuditError(f"Invalid surah_number: {number!r}")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise AuditError(f"Invalid ayah_count for surah {number}")
        if number in by_surah:
            raise AuditError(f"Duplicate source row for surah {number}")
        passages = row.get("passages")
        if not isinstance(passages, list) or not passages:
            raise AuditError(f"Surah {number} has no passages")

        previous_end = 0
        normalized = []
        for passage in passages:
            if not isinstance(passage, dict):
                raise AuditError(f"Invalid passage object in surah {number}")
            start, end = passage.get("start_ayah"), passage.get("end_ayah")
            locator = passage.get("source_locator")
            if any(isinstance(x, bool) or not isinstance(x, int) for x in (start, end)):
                raise AuditError(f"Non-integer passage range in surah {number}")
            if start <= previous_end or end < start or end > count:
                raise AuditError(
                    f"Surah {number}: overlapping or invalid passage range {start}-{end}"
                )
            if not isinstance(locator, str) or not locator.strip():
                raise AuditError(f"Surah {number} passage {start}-{end} lacks source_locator")
            normalized.append((start, end, locator.strip()))
            previous_end = end
        by_surah[number] = {"ayah_count": count, "passages": normalized}

    missing = sorted(set(range(1, SURAH_TOTAL + 1)) - set(by_surah))
    if missing:
        raise AuditError("Source missing surahs: " + ", ".join(map(str, missing)))
    return by_surah


def audit(source: Any, delivered: set[str], deferred: set[str]) -> dict[str, Any]:
    corpus = validate_source(source)
    parsed_delivered = {parse_ref(x) for x in delivered}
    parsed_deferred = {parse_ref(x) for x in deferred}
    overlap = parsed_delivered & parsed_deferred
    if overlap:
        raise AuditError("Ayahs appear in both delivered and deferred ledgers: " +
                         ", ".join(f"{s}:{a}" for s, a in sorted(overlap)))

    results = []
    for surah in range(1, SURAH_TOTAL + 1):
        row = corpus[surah]
        count = row["ayah_count"]
        for s, a in parsed_delivered | parsed_deferred:
            if s == surah and a > count:
                raise AuditError(f"Ledger verse {s}:{a} exceeds surah ayah count {count}")

        next_ayah = next(
            (a for a in range(1, count + 1)
             if (surah, a) not in parsed_delivered),
            None,
        )
        status, selected, note = "fully_accounted_for", None, ""
        if next_ayah is not None:
            if f"{surah}:{next_ayah}" in deferred:
                status, note = "blocked_deferred_ayah", "Next ayah is explicitly deferred"
            else:
                containing = next(
                    ((start, end, locator) for start, end, locator in row["passages"]
                     if start <= next_ayah <= end),
                    None,
                )
                if containing is None:
                    status, note = "source_gap", "No source passage contains the next untouched ayah"
                else:
                    start, end, locator = containing
                    if start != next_ayah:
                        status = "blocked_mid_passage"
                        note = f"Source passage {start}-{end} begins before next untouched ayah"
                    else:
                        used = [
                            a for a in range(start, end + 1)
                            if f"{surah}:{a}" in delivered or f"{surah}:{a}" in deferred
                        ]
                        if used:
                            status = "blocked_ledger_conflict"
                            note = "Passage intersects protected ayahs: " + ", ".join(map(str, used))
                        else:
                            status = "candidate_pending_review"
                            selected = {"start_ayah": start, "end_ayah": end,
                                        "source_locator": locator}
                            note = "Source-aligned candidate only; human review is still required"

        source_ranges = row["passages"]
        coverage_gaps = []
        coverage_cursor = 1
        for gap_start, gap_end, _ in source_ranges:
            if gap_start > coverage_cursor:
                coverage_gaps.append({"start_ayah": coverage_cursor, "end_ayah": gap_start - 1})
            coverage_cursor = gap_end + 1
        if coverage_cursor <= count:
            coverage_gaps.append({"start_ayah": coverage_cursor, "end_ayah": count})
        if coverage_gaps and status == "fully_accounted_for":
            status = "source_incomplete"
            note = "Passage index does not cover every ayah in this surah"

        results.append({
            "surah_number": surah,
            "ayah_count": count,
            "delivered_count": sum(1 for s, _ in parsed_delivered if s == surah),
            "deferred_count": sum(1 for s, _ in parsed_deferred if s == surah),
            "next_untouched_ayah": next_ayah,
            "status": status,
            "candidate": selected,
            "source_coverage_gaps": coverage_gaps,
            "note": note,
        })

    return {
        "schema_version": 1,
        "source": source["source"],
        "surah_count": SURAH_TOTAL,
        "delivered_ayah_count": len(delivered),
        "deferred_ayah_count": len(deferred),
        "surahs": results,
        "summary": {
            "candidate_pending_review": sum(x["status"] == "candidate_pending_review" for x in results),
            "blocked_mid_passage": sum(x["status"] == "blocked_mid_passage" for x in results),
            "blocked_deferred_ayah": sum(x["status"] == "blocked_deferred_ayah" for x in results),
            "fully_accounted_for": sum(x["status"] == "fully_accounted_for" for x in results),
            "surahs_with_source_gaps": sum(bool(x["source_coverage_gaps"]) for x in results),
        },
        "warning": "No candidate in this report is approved for production use.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--delivery-history", type=Path, default=Path("data/quran_delivery_history.json"))
    parser.add_argument("--deferred-ledger", type=Path, default=Path("data/quran_deferred_ayahs.json"))
    parser.add_argument("--output", type=Path, default=Path("global_quran_passage_audit.json"))
    args = parser.parse_args()

    try:
        source = read_json(args.source)
        delivered = refs_from_ledger(read_json(args.delivery_history), "delivery")
        deferred = refs_from_ledger(read_json(args.deferred_ledger), "deferred")
        report = audit(source, delivered, deferred)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    except AuditError as exc:
        parser.error(str(exc))
    print(f"Audited {SURAH_TOTAL} surahs; report: {args.output}")
    print(json.dumps(report["summary"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
