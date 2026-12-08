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


## Additional corpus candidate found (not approved)

A separate public repository advertises 745 Arabic-labelled thematic segments covering all 114 surahs: `mohammed-2-5/islamic-library-data/quran/quran_segments.json`. A structural check of the fetched JSON found 114 surahs, 745 ranges, no missing surahs, no range gaps, and no overlaps when compared with each row's stated ayah count. The labels and descriptions are authored dataset content; the repository README does not document a scholarly boundary methodology or per-range tafsir citations, and the repository API reports no declared repository license. Therefore this is a research lead only: do not copy its descriptions into this project, do not treat its ranges as religiously approved, and do not enable them for production without provenance/licensing review and verse-by-verse scholarly validation.

A read-only comparison against the current delivery and deferred ledgers yielded 8 structurally eligible next-passage candidates, 90 blocked because the next untouched ayah falls inside a passage that begins earlier, 1 blocked by a deferred ayah, and 15 surahs already complete. These are not approvals. Examples that match existing semantic work include the full Al-Fajr 89:21–30 passage and full Ash-Sharh 94:1–8; the current ledger already records the Al-Fajr verses as delivered, so they must not be resent. The index also correctly shows why a passage that starts at 1 cannot be resumed from ayah 8 in Al-Kahf or ayah 7 in Ya-Sin without a fresh reviewed boundary.

The corpus is useful as a cross-check against the Ibn Kathir passage index, not as a replacement for it. Keep source gaps visible and require human review of every selected range.


## Independent thematic-boundary reference discovered

The Qur'an QA 2023 research group publishes a Qur'anic Passage Collection (QPC) with 1,266 topical passages across all 114 surahs. Its dataset page states that the segmentation follows *Mushaf Al-Tafseel Al-Mawdoo'ee* (M. N. Swar, 2007), a printed thematic mushaf. The shared-task materials acknowledge Qur'an specialists and tafsir scholar Dr. Ahmad Shukri for scholarly advice during annotation of answers; this acknowledgement must not be misrepresented as proof that he reviewed or approved every QPC passage boundary. QPC is a topical segmentation reference, not a universal or binding recitation-boundary standard. The published GitLab project declares CC BY-NC-ND 4.0. This makes QPC a useful independent comparison, but this project must not copy, transform, bundle, or redistribute its passage file without separate permission. Use only public methodological descriptions to guide research, and retain independent source citations and human review decisions. Research also notes that thematic paragraphing can differ between translators/editions; therefore, disagreements between sources must remain visible rather than being silently resolved by automation.

A second research lead is the QSU dataset (2026), which reports 11,242 semantic units based on Waqf wa Ibtida' and word-level boundaries, but it is CC BY-NC 3.0 and uses a South Asian Taj Mushaf for verse-end waqf marks alongside Madina Mushaf intra-verse boundaries. It is not directly interchangeable with our Hafs ayah-level video segmentation and is not eligible for commercial redistribution without permission. Do not ingest it into production.


## Independent structural research corpus (cross-check only)

A 2026 Qur'anic Structural Research Corpus by Syed Raheel Shahzad is mirrored on Hugging Face under CC BY 4.0 and has an archival Figshare collection (DOI 10.6084/m9.figshare.c.8755176). Its passage-architecture layer records 556 inherited rukūʿ units, 442 internal boundary positions, 5,304 boundary-evidence records, and 1,766 nearby alternative-boundary controls. It explicitly preserves source-specific rukūʿ variants rather than treating one system as universal. This is potentially useful for identifying alternate boundary hypotheses in the 90 partial-overlap cases.

Critical limitations from the dataset card: the corpus is single-coder, has no independent recoding or inter-coder reliability, has not been externally validated, and explicitly says it does not provide interpretation of meaning. Direct inspection of the published boundary-evidence matrix adds a decisive limitation: speaker shift, addressee shift, topic completion, rhetorical closure, narrative turn, ʿamūd contribution, and counterevidence are marked UNCODED in the displayed records; nearby alternative boundaries are registered as UNSCORED. The 556-rukūʿ registry itself labels every inherited unit as not automatically semantically validated. Therefore this corpus is useful for locating historical boundary hypotheses and documenting source variants, but it is not an authoritative tafsir source and cannot approve a video passage. Do not treat the 442 internal positions as reviewed semantic cuts. If examined further, retain the evidence notes, alternative readings, source register, confidence scope, and negative controls together; do not extract a bare boundary list. Verify each proposed range independently against reliable tafsir/context and require qualified human review. CC BY 4.0 attribution is required for any permitted reuse.


## Rukūʿ research and source-convention comparison

A peer-reviewed 2024 article in the *Journal of Interdisciplinary Qur'anic Studies*, by researchers affiliated with Meybod University's Qur'an and Hadith Sciences department, treats rukūʿ as a potentially coherent thematic/discourse unit. It defines a rukūʿ as a cluster of verses sharing thematic and semantic coherence, typically beginning with a new subject and ending at a thematic/discourse transition. Its worked example is only one unit, Al-Naḥl 16:71–76; it is methodological support, not a complete reviewed map. Importantly, the article documents disagreement in total counts: 540, 555, 556, 584, and 730 have all been reported, and its own case study uses 555. It also compares the same Al-Naḥl passage against several tafsir outlines and shows that exegetes split or combine ranges differently. Thus rukūʿ is a strong candidate source family, not a single universally fixed boundary truth.

A second comparison documents a concrete convention difference: Quran Foundation's Content API exposes 558 rukūʿ units, while Tanzil's Quran Metadata v1.0 uses 556. A published comparison identifies four starts present only in the Quran Foundation convention (26:52, 26:69, 28:83, 31:31) and two starts present only in Tanzil (26:53, 26:70). This matters directly to the blocked-mid-passage review: a verse lying inside one source's rukūʿ may begin a unit in another convention. The difference must be retained as source disagreement, not automatically resolved by choosing the newer/larger count.

Licensing and handling: Quran Foundation's current developer terms define returned metadata as Quran Foundation Content, prohibit extracting/indexing it outside API responses, limit caching, and prohibit redistributing raw API data or derived datasets in a public repository. Do not scrape or bundle its 558-rukūʿ map. Tanzil publishes a separate Quran Metadata download, but the metadata page itself does not state a clear reuse license; do not assume the Quran-text CC BY license automatically covers the metadata. Obtain clarification or use the public metadata only as a manually consulted reference until licensing is clear. QUL's corresponding 558-rukūʿ download currently labels its license “Not yet confirmed”; do not ingest it.

Operational research rule: for each of the 90 blocked surahs, compare the next untouched ayah against (a) the 555/556-style Tanzil rukūʿ convention where rights permit, (b) the published tafsir passage groupings, and (c) other documented exegetical divisions. Record each source's exact range separately. A candidate may proceed only if its start is exactly the next untouched ayah, it contains no delivered/deferred ayah, and qualified review confirms the full discourse is coherent at both ends. If no source supports a clean start, leave it blocked; do not manufacture a new start merely to make the scheduler progress.

## Research interpretation rule

A topical passage boundary, a waqf/ibtida' recitation boundary, a tafsir discussion unit, and a translation paragraph boundary are related but distinct kinds of evidence. They must not be treated as interchangeable. A candidate range should record which kind of evidence supports it; where sources disagree, keep it pending and require qualified human review. The QPC and QSU datasets are research cross-checks only under their stated licenses, not production data sources for this project.

## Current limitation

Quran Ponder's Ibn Kathir index advertises 556 passages across every surah, but the published index does not currently provide complete verse coverage in at least three places: 43:16–25, 78:6–16 and 87:6–13. Those ranges must be researched from a reliable source and reviewed; they must not be filled by guessing. The existing PR #24 manifest is a small reviewed-candidate prototype, not a complete 114-surah passage corpus. The audit tool is the reusable corpus-wide foundation; it must not be described as a completed whole-Quran semantic dataset until the pinned source data is populated and passes full coverage validation.

## Research guardrails and current ledger exceptions (2026-12-08)

### What the literature can and cannot establish

The 2024 study “Rukūʿ as a Semantic Unit” describes rukūʿ as clusters with thematic/semantic coherence and notes materially different historical counts: 540, 556, 584, and 730. It also reports that exegetes sometimes adopt different thematic segmentations, with risks such as omitting opening verses of a discourse unit. This supports comparing source conventions and checking context; it does not establish one universally binding boundary map. Reference: https://iqs.sbu.ac.ir/article_106209_31559ce5abe78c6615d01fb11197de6f.pdf

The Oxford Handbook discussion of Qur'anic textual structure likewise describes methods using context, syntax, rhyme, speaker/addressee changes, parallelism, and discourse closure, while warning that intuitive thematic correlations can be subjective. Reference: https://almuslih.org/wp-content/uploads/2024/12/Shah-M-and-Abdel-Haleem-M-edd-%E2%80%93-The-Oxford-Handbook-of-Quranic-Studies-.pdf

Therefore:
- Rukūʿ marks, translation paragraph headings, NLP clusters, and topical datasets are candidate-finding evidence only.
- A boundary hypothesis must be checked against the Arabic passage in context and reliable tafsir, including both the opening and closure.
- Preserve disagreements between sources. Do not average ranges, vote by majority, or let a model infer a final boundary.
- A source that covers every ayah structurally is not thereby proof that every range is a coherent recitation passage.
- Approval must be by a qualified human reviewer with exact source references and review provenance; automation only validates the recorded decision.

### Existing deferred ayah that must not be silently bypassed

The current deferred ledger contains 18:19, originally deferred on 2026-11-20 because the complete Maher recording exceeded the then-applicable 60-second ceiling. This is historical state and remains protected from automatic reuse. Do not delete it, mark it delivered, or jump over it to select a later passage. Any future reconsideration requires an explicit, separately reviewed ledger decision and must preserve the ayah intact. The Yasser semantic-passage duration exception does not retroactively rewrite this historical Maher deferral.

### Current implementation boundary

The Yasser preparation path now retains a complete approved manifest range instead of partitioning it by the old 60-second audio budget. The renderer and delivery-attempt validator separately require matching semantic-boundary metadata and the complete ayah range; the Telegram file-size budget remains the practical delivery constraint. This behavior is still review-branch code and has not been proven by a scheduled end-to-end Telegram delivery. Do not describe it as production-ready.

## Manifest-to-ledger audit (2026-12-08)

A fresh read-only check of the current Yasser manifest against the branch's delivery and deferred ledgers found 9 manifest entries: all 9 are `pending_review`, and none is selected or production-eligible. All 9 ranges are currently clear of the 603 delivered ayah references and the one deferred reference (18:19). This establishes only ledger compatibility; it does not validate the religious correctness of the proposed boundaries.

The nine entries are:
- Ash-Sharh 94:1–8
- Al-Mumtahanah 60:1–3, 4–6, 7–9, 10–11, 12, and 13
- Al-Bayyinah 98:5–8
- Ya-Sin 36:8–12

No new passage was approved, no Quran text was changed, and no delivery ledger was modified. The next corpus-wide task remains to investigate the 90 partial-overlap cases against independent, legally usable source references while retaining each source's exact boundary convention and leaving unsupported cases blocked.

## External thematic-segment cross-check (2026-12-08)

A read-only comparison was performed against the public research lead
`mohammed-2-5/islamic-library-data/quran/quran_segments.json`
(file blob SHA `9219b6c66b11378823a60a11e8b3318e8405a9eb`). The file declares
745 segments across 114 surahs. This is **not** an approved canonical source:
the repository does not provide adequate per-boundary tafsir provenance or a
clear license for the segment map, and its thematic labels are not a substitute
for qualified review. Do not ingest, redistribute, or use it to approve a
production boundary.

Compared read-only with the current delivery and deferred ledgers on this
review branch (603 delivered ayah references; one deferred reference, 18:19):

- 15 surahs are fully accounted for.
- 90 surahs have a next untouched ayah that falls inside an external segment
  whose start is earlier than that ayah. These are blocked; do not jump to the
  next external segment or infer a replacement boundary.
- 9 surahs have an external segment beginning exactly at the next untouched
  ayah. These are research leads only, pending independent source validation
  and human review.
- No source gaps were reported by this external map, but complete numerical
  coverage does not establish semantic correctness, scholarly provenance, or
  reuse rights.

The nine exact-start leads are 12:4, 18:32, 33:1, 60:1, 68:8, 83:7, 84:7,
93:9, and 94:1. These references are **not** approved passage ranges. The
external map's corresponding end boundaries must not be copied into the live
manifest. This read-only audit made no changes to either ledger, the live
manifest, Quran text, production branch, Cron, or Telegram delivery.

Next research step: resolve the 90 blocked cases using independently citable,
legally reusable scholarly references, one surah at a time. Where no reliable
source establishes a complete passage beginning exactly at the next untouched
ayah, keep that surah blocked. No model-generated boundary is eligible for
approval.

## Ibn Kathir index cross-check — first blocked batch (2026-12-08)

The Quran Ponder index identifies itself as an abridged English presentation of
Tafsir Ibn Kathir, sourced from the Arabic via the Quranic Universal Library,
and lists 556 grouped passages across the surahs:
https://quranponder.com/ponder/tafsir/ibn-kathir/

For the first ten blocked surahs in the current ledger audit, the index places
the next untouched ayah inside a larger passage whose start is already
delivered:

| Surah | Next untouched ayah | Ibn Kathir index grouping |
|---|---:|---:|
| 2 Al-Baqarah | 4 | 2:1–7 |
| 3 Ali 'Imran | 4 | 3:1–9 |
| 4 An-Nisa | 2 | 4:1–10 |
| 5 Al-Ma'idah | 2 | 5:1–5 |
| 6 Al-An'am | 3 | 6:1–10 |
| 7 Al-A'raf | 3 | 7:1–10 |
| 8 Al-Anfal | 4 | 8:1–10 |
| 9 At-Tawbah | 3 | 9:1–6 |
| 10 Yunus | 2 | 10:1–10 |
| 11 Hud | 3 | 11:1–8 |

This is evidence to keep these ten next-ayah positions blocked under this
source convention; it does not authorize inventing a new boundary at the next
untouched ayah. For Al-Baqarah specifically, the 2:1–7 page's Ibn Kathir
commentary explains that the opening four ayat describe the believers and
that the attributes are interdependent. This supports treating 2:4 as part
of the already-started passage, not as an independent continuation:
https://quranponder.com/ponder/2/tafsir/ibn-kathir/1-7/

### Cross-check of the nine external-map exact-start leads

The same Ibn Kathir index independently lists these groupings:

- 18:32–44 — agrees with the external lead's start and end.
- 33:1–8 — agrees with the external lead's start and end.
- 60:1–6 — agrees on the start 60:1, but **not** the proposed end 60:3.
- 94:1–8 — agrees with the external lead's start and end.
- For 12:4, 68:8, 83:7, 84:7, and 93:9, the Ibn Kathir index groups the
  next untouched ayah inside a passage that starts earlier; it does not
  independently confirm those starts.

All nine live-manifest entries remain `pending_review`. The 60:1–3
subdivision must not be treated as confirmed by the Ibn Kathir index, which
groups 60:1–6 together. This is source comparison only, not religious
approval or a production selection decision. No manifest, ledger, Quran text,
production branch, Cron, or Telegram output was changed by this research.


## Ibn Kathir index cross-check — next blocked batch (2026-12-08)

A second read-only comparison was made against the same Quran Ponder Ibn
Kathir index, using the current branch's delivery history and deferred ledger.
The current audit state remains 603 delivered ayah references and one deferred
reference (18:19). The next untouched positions in surahs 12–21 are:

| Surah | Next untouched ayah | Ibn Kathir index grouping |
|---|---:|---:|
| 12 Yusuf | 4 | 12:1–6 |
| 13 Ar-Ra'd | 2 | 13:1–7 |
| 14 Ibrahim | 3 | 14:1–6 |
| 15 Al-Hijr | 5 | 15:1–15 |
| 16 An-Nahl | 3 | 16:1–9 |
| 17 Al-Isra | 4 | 17:1–10 |
| 18 Al-Kahf | 32 | 18:32–44 |
| 19 Maryam | 5 | 19:1–15 |
| 20 Taha | 8 | 20:1–24 |
| 21 Al-Anbiya | 3 | 21:1–10 |

For nine of these ten positions (12–17 and 19–21), the next untouched ayah
falls inside an Ibn Kathir index passage that begins before it. Those positions
remain blocked; do not create a fresh boundary at the next untouched ayah or
skip to a later passage. Surah Al-Kahf is the single exception in this batch:
the index explicitly groups 18:32–44 as a passage, matching the next untouched
ayah 18:32 and the earlier external-map lead. This is stronger source
convergence for that candidate, but it remains a research lead only: do not
change its manifest status from pending_review without qualified human review
of the Arabic, translation mapping, and tafsir context.

This index is an abridged English presentation of Ibn Kathir, not an absolute
boundary ruling. Its grouping convention is evidence for this audit only.
No Quran text, manifest, delivery/deferred ledger, production branch, Cron,
or Telegram output was changed by this comparison.


## Ibn Kathir index cross-check — next blocked batch (2026-12-08)

A third read-only comparison was made against the same Quran Ponder Ibn
Kathir index. The current delivery/deferred state remains 603 delivered ayah
references and one deferred reference (18:19). The next untouched positions
in surahs 22–31 are:

| Surah | Next untouched ayah | Ibn Kathir index grouping |
|---|---:|---:|
| 22 Al-Hajj | 3 | 22:1–10 |
| 23 Al-Mu'minun | 7 | 23:1–22 |
| 24 An-Nur | 3 | 24:1–10 |
| 25 Al-Furqan | 4 | 25:1–9 |
| 26 Ash-Shu'ara | 5 | 26:1–9 |
| 27 An-Naml | 4 | 27:1–14 |
| 28 Al-Qasas | 4 | 28:1–13 |
| 29 Al-'Ankabut | 4 | 29:1–13 |
| 30 Ar-Rum | 4 | 30:1–10 |
| 31 Luqman | 6 | 31:1–11 |

For all ten surahs, the next untouched ayah lies inside an Ibn Kathir index
passage whose start has already been delivered. Keep all ten positions
blocked: do not create a new start at the next untouched ayah, skip to a later
passage, or infer a substitute boundary. In particular, the previous delivery
of 31:1–5 does not make 31:6 a new independent start under this source's
31:1–11 grouping.

This is an index-level source comparison, not an absolute boundary ruling or
religious approval. No manifest entry was added or approved. No Quran text,
delivery/deferred ledger, production branch, Cron, or Telegram output was
changed by this research.

Source: Quran Ponder, Tafsir Ibn Kathir index (556 grouped passages):
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 32–41 (2026-12-08)

A fourth read-only comparison was made against the Quran Ponder Ibn Kathir
index, after recalculating the next untouched ayah from the current branch
delivery-history ledger. The ledger still contains 603 delivered ayah
references; the deferred ledger still contains 18:19. The next untouched
positions in this batch are:

| Surah | Next untouched ayah | Ibn Kathir index grouping | Audit result |
|---|---:|---:|---|
| 32 As-Sajdah | 4 | 32:1–11 | Blocked: grouping starts earlier |
| 33 Al-Ahzab | 1 | 33:1–8 | Exact-start research candidate |
| 34 Saba | 3 | 34:1–9 | Blocked: grouping starts earlier |
| 35 Fatir | 2 | 35:1–7 | Blocked: grouping starts earlier |
| 36 Ya-Sin | 8 | 36:1–12 | Blocked: grouping starts earlier |
| 37 As-Saffat | 8 | 37:1–21 | Blocked: grouping starts earlier |
| 38 Sad | 4 | 38:1–14 | Blocked: grouping starts earlier |
| 39 Az-Zumar | 3 | 39:1–9 | Blocked: grouping starts earlier |
| 40 Ghafir | 5 | 40:1–9 | Blocked: grouping starts earlier |
| 41 Fussilat | 6 | 41:1–8 | Blocked: grouping starts earlier |

Nine of these ten next-ayah positions fall inside an Ibn Kathir index passage
whose opening ayah has already been delivered. Keep them blocked: do not
create a new boundary at the next untouched ayah, skip forward to a later
group, or infer a substitute cut. Surah Al-Ahzab is the sole exact-start
candidate in this batch: the index groups 33:1–8 and the next untouched ayah
is 33:1. This agrees with the previously recorded external-map lead for
33:1–8, but remains a research lead only. It must stay pending until a
qualified human reviewer checks the Arabic passage, translation alignment,
and tafsir context and records review provenance.

This is an index-level comparison, not a binding boundary ruling or religious
approval. No manifest entry was added or approved. No Quran text,
delivery/deferred ledger, production branch, Cron, or Telegram output was
changed by this research.

Source: Quran Ponder, Tafsir Ibn Kathir index (556 grouped passages):
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 42–51 (2026-12-08)

A fifth read-only comparison was made against the Quran Ponder Ibn Kathir
index after recalculating the next untouched ayah from the current review
branch ledgers. The delivery history contains 603 delivered ayah references;
the deferred ledger contains one reference, 18:19. The next untouched
positions are:

| Surah | Next untouched ayah | Ibn Kathir index grouping | Audit result |
|---|---:|---:|---|
| 42 Ash-Shuraa | 5 | 42:1–9 | Blocked: grouping starts earlier |
| 43 Az-Zukhruf | 8 | 43:1–15 | Blocked: grouping starts earlier |
| 44 Ad-Dukhan | 5 | 44:1–29 | Blocked: grouping starts earlier |
| 45 Al-Jathiyah | 4 | 45:1–11 | Blocked: grouping starts earlier |
| 46 Al-Ahqaf | 4 | 46:1–10 | Blocked: grouping starts earlier |
| 47 Muhammad | 3 | 47:1–11 | Blocked: grouping starts earlier |
| 48 Al-Fath | 4 | 48:1–10 | Blocked: grouping starts earlier |
| 49 Al-Hujurat | 2 | 49:1–10 | Blocked: grouping starts earlier |
| 50 Qaf | 4 | 50:1–15 | Blocked: grouping starts earlier |
| 51 Adh-Dhariyat | 19 | 51:1–23 | Blocked: grouping starts earlier |

All ten next-ayah positions fall inside an Ibn Kathir index passage whose
opening ayah has already been delivered. Keep all ten blocked under this
source convention: do not create a new boundary at the next untouched ayah,
skip forward to a later group, or infer a replacement cut. In particular,
51:19 remains inside the index grouping 51:1–23 even though 51:13–18 have
also been delivered; it is not an independent continuation according to this
index.

This is an index-level comparison, not a binding boundary ruling or religious
approval. No candidate was added or approved. No Quran text, manifest,
delivery/deferred ledger, production branch, Cron, or Telegram output was
changed by this research.

Source: Quran Ponder, Tafsir Ibn Kathir index (556 grouped passages):
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 52–61 (2026-12-08)

A sixth read-only comparison was made against the Quran Ponder Ibn Kathir
index after recalculating the next untouched ayah from the current review
branch ledgers. The delivery history contains 603 delivered ayah references;
the deferred ledger contains one reference, 18:19. The next untouched
positions are:

| Surah | Next untouched ayah | Ibn Kathir index grouping | Audit result |
|---|---:|---:|---|
| 52 At-Tur | 9 | 52:1–28 | Blocked: grouping starts earlier |
| 53 An-Najm | 10 | 53:1–25 | Blocked: grouping starts earlier |
| 54 Al-Qamar | 6 | 54:1–22 | Blocked: grouping starts earlier |
| 55 Ar-Rahman | 9 | 55:1–25 | Blocked: grouping starts earlier |
| 56 Al-Waqi'ah | 9 | 56:1–38 | Blocked: grouping starts earlier |
| 57 Al-Hadid | 4 | 57:1–10 | Blocked: grouping starts earlier |
| 58 Al-Mujadila | 2 | 58:1–6 | Blocked: grouping starts earlier |
| 59 Al-Hashr | 3 | 59:1–10 | Blocked: grouping starts earlier |
| 60 Al-Mumtahanah | 1 | 60:1–6 | Exact-start source lead; end disagreement |
| 61 As-Saff | 4 | 61:1–9 | Blocked: grouping starts earlier |

Nine positions fall inside an Ibn Kathir index passage whose opening ayah
has already been delivered. Keep those nine blocked; do not create a new
boundary at the next untouched ayah or skip forward. Surah Al-Mumtahanah is
the sole exact-start position: the index groups 60:1–6 and the next untouched
ayah is 60:1. However, this source does **not** support splitting that group
at 60:3: its range is 60:1–6. The existing manifest's pending subdivisions
60:1–3 and 60:4–6 therefore remain unconfirmed and must not be approved or
rewritten on this evidence alone. Qualified human review of the full Arabic
context and reliable tafsir is still required.

This is an index-level comparison, not a binding boundary ruling or
religious approval. No candidate was added or approved. No Quran text,
manifest, delivery/deferred ledger, production branch, Cron, or Telegram
output was changed by this research.

Source: Quran Ponder, Tafsir Ibn Kathir index (556 grouped passages):
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 62–71 (2026-12-08)

A seventh read-only comparison was made against the Quran Ponder Ibn Kathir
index after recalculating the next untouched ayah from the current review
branch ledgers. The delivery history contains 603 delivered ayah references;
the deferred ledger contains one reference, 18:19. The next untouched
positions are:

| Surah | Next untouched ayah | Ibn Kathir index grouping | Audit result |
|---|---:|---:|---|
| 62 Al-Jumu'ah | 4 | 62:1–8 | Blocked: grouping starts earlier |
| 63 Al-Munafiqun | 2 | 63:1–8 | Blocked: grouping starts earlier |
| 64 At-Taghabun | 3 | 64:1–10 | Blocked: grouping starts earlier |
| 65 At-Talaq | 2 | 65:1–7 | Blocked: grouping starts earlier |
| 66 At-Tahrim | 3 | 66:1–7 | Blocked: grouping starts earlier |
| 67 Al-Mulk | 3 | 67:1–14 | Blocked: grouping starts earlier |
| 68 Al-Qalam | 8 | 68:1–33 | Blocked: grouping starts earlier |
| 69 Al-Haqqah | 7 | 69:1–37 | Blocked: grouping starts earlier |
| 70 Al-Ma'arij | 9 | 70:1–35 | Blocked: grouping starts earlier |
| 71 Nuh | 4 | 71:1–20 | Blocked: grouping starts earlier |

All ten next-ayah positions fall inside an Ibn Kathir index passage whose
opening ayah has already been delivered. Keep all ten blocked under this
source convention: do not create a new boundary at the next untouched ayah,
skip forward to a later group, or infer a replacement cut. In particular,
the next untouched ayah 68:8 is still inside the index grouping 68:1–33;
the previously identified external-map lead at 68:8 is not independently
confirmed by this Ibn Kathir index.

This is an index-level comparison, not a binding boundary ruling or
religious approval. No candidate was added or approved. No Quran text,
manifest, delivery/deferred ledger, production branch, Cron, or Telegram
output was changed by this research.

Source: Quran Ponder, Tafsir Ibn Kathir index (556 grouped passages):
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 72–81 (2026-12-08)

A read-only comparison was made against the Quran Ponder Ibn Kathir index
after recalculating next untouched positions from the current review-branch
ledgers (603 delivered ayah references; deferred reference 18:19).

| Surah | Next untouched ayah | Ibn Kathir index grouping | Audit result |
|---|---:|---|---|
| 72 Al-Jinn | 5 | 72:1–19 | Blocked: grouping starts earlier |
| 73 Al-Muzzammil | 8 | 73:1–19 | Blocked: grouping starts earlier |
| 74 Al-Muddaththir | 11 | 74:1–31 | Blocked: grouping starts earlier |
| 75 Al-Qiyamah | 8 | 75:1–30 | Blocked: grouping starts earlier |
| 76 Al-Insan | 5 | 76:1–22 | Blocked: grouping starts earlier |
| 77 Al-Mursalat | 10 | 77:1–40 | Blocked: grouping starts earlier |
| 78 An-Naba | 9 | No indexed passage covers 78:6–16 | Source gap: remain blocked |
| 79 An-Nazi'at | 13 | 79:1–26 | Blocked: grouping starts earlier |
| 80 'Abasa | 12 | 80:1–42 | Blocked: grouping starts earlier |
| 81 At-Takwir | 11 | 81:1–29 | Blocked: grouping starts earlier |

Nine positions lie inside an index grouping whose opening ayah has already
been delivered. Keep those nine blocked; do not create a new boundary at
the next untouched ayah or jump to a later indexed passage. The remaining
position, 78:9, falls in the known index coverage gap between 78:1–5 and
78:17–30. It must remain blocked as a source gap; do not infer a boundary
or skip forward to 78:17.

The index also lists only 73:1–19 and 75:1–30 for those surahs; this
comparison does not infer anything about their unlisted final ayat.
These are source-index findings, not religious approval or final rulings
on semantic boundaries. No candidate was added or approved. No Quran
text, manifest, delivery/deferred ledger, production branch, Cron, or
Telegram output was changed.

Source: Quran Ponder, Tafsir Ibn Kathir index, lines 232–268:
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 82–91 (2026-12-08)

A read-only comparison was made against the Quran Ponder Ibn Kathir index
after recalculating next untouched positions from the current review-branch
ledgers (603 delivered ayah references; deferred reference 18:19).

| Surah | Next untouched position | Ibn Kathir index grouping | Audit result |
|---|---:|---|---|
| 82 Al-Infitar | 10 | 82:1–19 | Blocked: grouping starts earlier |
| 83 Al-Mutaffifin | 7 | 83:1–36 | Blocked: grouping starts earlier |
| 84 Al-Inshiqaq | 7 | 84:1–25 | Blocked: grouping starts earlier |
| 85 Al-Buruj | 9 | 85:1–22 | Blocked: grouping starts earlier |
| 86 At-Tariq | 7 | 86:1–17 | Blocked: grouping starts earlier |
| 87 Al-A'la | 8 | 87:1–5 and 87:14–19 | Source gap: 87:6–13 is not covered |
| 88 Al-Ghashiyah | 10 | 88:1–26 | Blocked: grouping starts earlier |
| 89 Al-Fajr | 31 (surah complete) | 89:1–30 | Fully delivered; no next ayah |
| 90 Al-Balad | 9 | 90:1–20 | Blocked: grouping starts earlier |
| 91 Ash-Shams | 10 | 91:1–15 | Blocked: grouping starts earlier |

Eight next-ayah positions fall inside an index grouping whose opening ayah
has already been delivered. Keep those eight blocked; do not create a new
boundary at the next untouched ayah or jump to another passage. Al-A'la
87:8 falls in the known index coverage gap 87:6–13 and must remain blocked
as a source gap. Al-Fajr 89 is fully delivered (all 30 ayat); do not select
or resend it.

These are source-index findings, not religious approval or final rulings
on semantic boundaries. No candidate was added or approved. No Quran
text, manifest, delivery/deferred ledger, production branch, Cron, or
Telegram output was changed.

Source: Quran Ponder, Tafsir Ibn Kathir index, including entries for
surahs 82–91:
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 92–101 (2026-12-08)

A read-only comparison was made against the Quran Ponder Ibn Kathir index
after recalculating next untouched positions from the current review-branch
ledgers (603 delivered ayah references; deferred reference 18:19).

| Surah | Next untouched position | Ibn Kathir index grouping | Audit result |
|---|---:|---|---|
| 92 Al-Layl | 13 | 92:1–21 | Blocked: grouping starts earlier |
| 93 Ad-Duha | 9 | 93:1–11 | Blocked: grouping starts earlier |
| 94 Ash-Sharh | 1 | 94:1–8 | Exact-start candidate; existing manifest entry remains pending review |
| 95 At-Tin | 7 | 95:1–8 | Blocked: grouping starts earlier |
| 96 Al-'Alaq | 10 | 96:1–19 | Blocked: grouping starts earlier |
| 97 Al-Qadr | Surah complete | 97:1–5 | Fully delivered; no next ayah |
| 98 Al-Bayyinah | 5 | 98:1–8 | Blocked: grouping starts earlier |
| 99 Az-Zalzalah | Surah complete | 99:1–8 | Fully delivered; no next ayah |
| 100 Al-'Adiyat | 11 | 100:1–11 | Blocked: grouping starts earlier |
| 101 Al-Qari'ah | Surah complete | 101:1–11 | Fully delivered; no next ayah |

Six positions (92:13, 93:9, 95:7, 96:10, 98:5, 100:11) lie inside
index groupings whose opening ayah has already been delivered. Keep all six
blocked; do not create a new boundary at the next untouched ayah or jump
to a later passage. Surahs 97, 99, and 101 are fully delivered and must not
be selected or resent.

Surah 94 is the one exact-start match: the next untouched ayah is 94:1 and
the index groups 94:1–8. This corroborates the start and whole-surah range
as a research lead, but the existing manifest entry remains pending human
review. Do not approve it automatically.

These are source-index findings, not religious approval or final rulings
on semantic boundaries. No candidate was added or approved. No Quran
text, manifest, delivery/deferred ledger, production branch, Cron, or
Telegram output was changed.

Source: Quran Ponder, Tafsir Ibn Kathir index, entries for surahs 92–101:
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 102–111 (2026-12-08)

A read-only comparison was made against the Quran Ponder Ibn Kathir index
after recalculating next untouched positions from the current review-branch
ledgers (603 delivered ayah references; deferred reference 18:19).

| Surah | Next untouched position | Ibn Kathir index grouping | Audit result |
|---|---:|---|---|
| 102 At-Takathur | 8 | 102:1–8 | Blocked: next ayah remains inside the indexed passage |
| 103 Al-'Asr | Surah complete | 103:1–3 | Fully delivered; no next ayah |
| 104 Al-Humazah | 9 | 104:1–9 | Blocked: next ayah remains inside the indexed passage |
| 105 Al-Fil | Surah complete | 105:1–5 | Fully delivered; no next ayah |
| 106 Quraysh | Surah complete | 106:1–4 | Fully delivered; no next ayah |
| 107 Al-Ma'un | 2 | 107:1–7 | Blocked: grouping starts earlier |
| 108 Al-Kawthar | Surah complete | 108:1–3 | Fully delivered; no next ayah |
| 109 Al-Kafirun | Surah complete | 109:1–6 | Fully delivered; no next ayah |
| 110 An-Nasr | Surah complete | 110:1–3 | Fully delivered; no next ayah |
| 111 Al-Masad | Surah complete | 111:1–5 | Fully delivered; no next ayah |

Three positions (102:8, 104:9, 107:2) remain inside indexed passages
whose opening ayah has already been delivered. Keep them blocked; do not
treat the final ayah of an already-started full-surah passage as a new
standalone selection, and do not create a boundary at 107:2.

The other seven surahs in this batch are fully delivered and must not be
selected or resent. This is a source-index comparison, not religious
approval or a final ruling on semantic boundaries. No candidate was
added or approved. No Quran text, manifest, delivery/deferred ledger,
production branch, Cron, or Telegram output was changed.

Source: Quran Ponder, Tafsir Ibn Kathir index, entries for surahs 102–111:
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Ibn Kathir index cross-check — surahs 112–114 (2026-12-08)

Final read-only batch. Next untouched positions were recalculated from the
current review-branch ledgers: 603 delivered ayah references; deferred
reference 18:19.

| Surah | Next untouched position | Ibn Kathir index grouping | Audit result |
|---|---:|---|---|
| 112 Al-Ikhlas | 5 (surah has 4 ayat) | 112:1–4 | Fully delivered |
| 113 Al-Falaq | 6 (surah has 5 ayat) | 113:1–5 | Fully delivered |
| 114 An-Nas | 7 (surah has 6 ayat) | 114:1–6 | Fully delivered |

All three final surahs are fully accounted for in the delivery ledger.
Do not select or resend them. The Ibn Kathir index groups each as one
complete-surah passage, consistent with the ledger state.

This completes the index-level review of all 114 surahs against the current
delivery/deferred ledgers. It does not mean every surah is eligible for
selection: many next-ayah positions remain blocked inside already-started
passages, and known index coverage gaps remain blocked. Exact-start leads
remain pending human review; no automatic religious approval is implied.
No Quran text, manifest, delivery/deferred ledger, production branch,
Cron, or Telegram output was changed by this final research batch.

Source: Quran Ponder, Tafsir Ibn Kathir index, entries 112:1–4,
113:1–5, and 114:1–6:
https://quranponder.com/ponder/tafsir/ibn-kathir/


## Consolidated 114-surah research report (2026-12-08)

### Scope and ledger snapshot

All 114 surahs were compared read-only with the Quran Ponder abridged Ibn Kathir passage index and the review-branch delivery/deferred ledgers. At the time of the checks, the delivery history contained 603 delivered ayah references and the deferred ledger contained one protected reference: 18:19. The external thematic-segment comparison used the same ledger snapshot. These counts are a dated research snapshot, not live production state.

The Quran Ponder index describes itself as an abridged English presentation of Tafsir Ibn Kathir, sourced via the Quranic Universal Library, and lists 556 grouped passages. It is one documented source convention, not a universally binding recitation-boundary standard.

### Full-corpus result by source convention

**Quran Ponder / Ibn Kathir index comparison (114 surahs):**

| Classification | Surahs | Meaning |
|---|---:|---|
| Fully delivered | 15 | No untouched ayah remains; do not resend |
| Next ayah inside an earlier-starting indexed passage | 93 | Block; do not invent a new start or skip ahead |
| Exact-start research lead | 4 | 18:32–44, 33:1–8, 60:1–6, 94:1–8; pending review |
| Next untouched ayah falls in an index coverage gap | 2 | 78:9 and 87:8; remain blocked |
| **Total** | **114** | |

The four exact-start leads are not four approvals. The index agrees with the start and end for 18:32–44, 33:1–8, and 94:1–8. For Al-Mumtahanah, it supports a passage beginning at 60:1 but groups it through 60:6; it does not validate the proposed split at 60:3. Keep all of these as research leads pending qualified human review.

The index has three known uncovered ranges: 43:16–25, 78:6–16, and 87:6–13. In this ledger snapshot, the next untouched ayah falls in the latter two gaps (78:9 and 87:8). The 43:16–25 gap remains a source completeness issue even though the current next untouched ayah 43:8 is already blocked inside the earlier indexed passage 43:1–15.

**Independent external thematic-segment map comparison (114 surahs):**

| Classification | Surahs | Meaning |
|---|---:|---|
| Fully delivered | 15 | No untouched ayah remains |
| Next ayah inside an earlier-starting external segment | 90 | Block |
| External segment begins exactly at next untouched ayah | 9 | Research leads only |
| **Total** | **114** | |

The nine external-map leads are 12:4, 18:32, 33:1, 60:1, 68:8, 83:7, 84:7, 93:9, and 94:1. This map has no reported numerical coverage gaps, but its segment file has insufficient boundary-level scholarly provenance and no clear reuse license. It is not eligible as a canonical source and must not be copied into the project or used to approve a boundary.

### Cross-source comparison of exact-start leads

- 18:32–44: start and end agree between the external map and Ibn Kathir index.
- 33:1–8: start and end agree.
- 94:1–8: start and end agree.
- 60:1: both sources support the start, but Ibn Kathir groups 60:1–6; the proposed 60:1–3 / 60:4–6 split remains unresolved.
- 12:4, 68:8, 83:7, 84:7, and 93:9: the Ibn Kathir index places each next untouched ayah inside a passage that began earlier, so it does not independently confirm these starts.

No majority vote or automatic source precedence is permitted. Keep exact ranges from each source separately and record disagreements.

### Current manifest and implementation status

The Yasser manifest still contains nine entries, all pending_review: Ash-Sharh 94:1–8; Al-Mumtahanah 60:1–3, 4–6, 7–9, 10–11, 12, and 13; Al-Bayyinah 98:5–8; and Ya-Sin 36:8–12. None is approved or production eligible. Ledger compatibility does not establish religious correctness. In particular, the Ibn Kathir index does not confirm the proposed 60:1–3 split; it groups 98:5 within 98:1–8 and 36:8 within 36:1–12.

PR #24 remains open and draft on feat/yasser-semantic-passage-boundaries, based on feature/telegram-review-notifications. It is not merged. Its Yasser-only implementation and audit work have not been proven by a scheduled end-to-end Telegram delivery. No production integration is authorized by this report.

### Protected invariants and next gates

- Never alter, omit, reorder, duplicate, or truncate Quran ayat to fit a target duration. Preserve complete semantic passages.
- Keep 18:19 deferred; do not delete it, mark it delivered, or jump over it. Any reconsideration needs a separate explicit ledger decision.
- Do not fill the source gaps 43:16–25, 78:6–16, or 87:6–13 by guessing.
- Compare the 93 Ibn Kathir blocked cases against additional independently citable and legally usable scholarly sources; preserve each source's exact segmentation convention.
- Obtain qualified human review for every proposed passage, including Arabic context, Saheeh International alignment, tafsir context, and recorded reviewer/date/source provenance.
- Populate and validate a complete pinned source corpus before claiming whole-Quran coverage. Then run full tests and a separate test-only end-to-end workflow verification.
- Keep Maher, the production branch, Cron, secrets, Telegram delivery, and TikTok publishing untouched until a separate explicit approval.

**Final conclusion:** the 114-surah research comparison is complete, but the semantic passage corpus is not. The current evidence identifies blocked positions, source gaps, and a small number of candidate starts; it does not provide a complete, legally cleared, human-approved map for production. No candidate was approved and no Quran text, manifest, delivery/deferred ledger, production branch, Cron, or Telegram output was changed while preparing this consolidated report.
