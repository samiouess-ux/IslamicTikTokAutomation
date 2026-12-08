# Global Quran semantic passage engine

## Goal

Audit all 114 surahs as one corpus, not as a sequence of hand-picked surahs. The engine must never create a cut from duration, verse count, or a guessed meaning. It consumes a complete, sourced passage map, compares it with the durable delivery/deferred ledgers, and produces a full-corpus report.

## Data contract

The canonical source file will be `data/quran_semantic_passages.source.json`:

```json
{
  "schema_version": 1,
  "source": {
    "title": "Named tafsir passage index",
    "url": "https://...",
    "edition": "Pinned edition/version",
    "retrieved_at": "YYYY-MM-DD"
  },
  "surahs": [
    {
      "surah_number": 1,
      "ayah_count": 7,
      "passages": [
        {"start_ayah": 1, "end_ayah": 7, "source_locator": "1:1-7"}
      ]
    }
  ]
}
```

The canonical corpus must ultimately cover all 114 surahs and every ayah exactly once in ordered, non-overlapping passages. During source research, partial maps are allowed only so the auditor can expose exact uncovered ranges; they are never considered complete or production-eligible. A source record is not automatically religious approval: source provenance and human review remain separate.

## Corpus audit

`src/audit_global_quran_passages.py` validates the whole 114-surah input and compares it with `data/quran_delivery_history.json` and `data/quran_deferred_ayahs.json`. It rejects missing surahs, overlaps and invalid ranges, and reports each uncovered ayah interval explicitly. A source gap at the next untouched ayah blocks selection; later passages are never skipped over that gap. For each surah it reports:
- delivered and deferred ayahs;
- the next untouched ayah;
- whether a source passage starts exactly there;
- whether a source passage crosses already delivered/deferred ayahs;
- whether the next complete passage is a review candidate, blocked, or requires source data.

A candidate remains `pending_review`. It cannot enter production selection merely because it appears in a tafsir index.

## Safety invariants

1. All 114 surahs are audited in one run.
2. The final pinned source map must account for every ayah; during ingestion, every source gap is explicit and blocks selection, never silently bridged.
3. Already delivered or deferred ayahs are never selected again.
4. No passage is shortened, extended, reordered, or split to satisfy a video duration.
5. A passage beginning before the next untouched ayah is blocked; the engine never skips the already-published opening verses to start mid-passage.
6. Missing or ambiguous source data fails closed and is listed in the report.
7. Human review of Arabic text, Saheeh International mapping, and tafsir context is required before approval.
8. This engine is Yasser-only until separately reviewed. Maher and the production workflow remain unchanged.

## Rollout gates

- Gate A: obtain and pin a complete, legally usable passage-index source covering all 114 surahs.
- Gate B: run corpus validation and reconcile all 6,236 ayahs against authoritative surah counts.
- Gate C: review candidate boundaries; pending candidates remain inert.
- Gate D: unit tests and full CI on the isolated feature branch.
- Gate E: separate end-to-end test-only workflow verification.
- Gate F: explicit user approval before any production integration. No Cron, production render, Telegram delivery, or TikTok publishing is triggered by this branch.

## Current limitation

Quran Ponder's Ibn Kathir index advertises 556 passages across every surah, but the published index does not currently provide complete verse coverage in at least three places: 43:16–25, 78:6–16 and 87:6–13. Those ranges must be researched from a reliable source and reviewed; they must not be filled by guessing. The existing PR #24 manifest is a small reviewed-candidate prototype, not a complete 114-surah passage corpus. The audit tool is the reusable corpus-wide foundation; it must not be described as a completed whole-Quran semantic dataset until the pinned source data is populated and passes full coverage validation.
