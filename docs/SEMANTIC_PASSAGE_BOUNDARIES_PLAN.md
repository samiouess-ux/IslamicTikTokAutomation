# Semantic Quran Passage Boundaries — Design Plan

Status: Yasser-only semantic selection, review-render, and delivery-reservation support implemented on the feature branch. PR #24 is open as a draft; nothing is merged into production.
Target branch: `feat/yasser-semantic-passage-boundaries`
Production base: `feature/telegram-review-notifications`

## Goal

Choose each Yasser video as a complete, contiguous Quran passage whose ending does not split a connected meaning. Duration is secondary: the system may produce longer videos when needed. Quran text, verse order, recitation audio, and translation mapping must remain exact.

## Non-negotiable invariants

- Never edit, normalize, paraphrase, omit, duplicate, or reorder Quran ayah text.
- A video contains only a contiguous range of complete ayahs from one surah.
- Delivery history remains authoritative: already delivered or explicitly deferred ayahs are never silently reused or skipped.
- A boundary change applies only to future, not-yet-delivered ayahs. It cannot repair or rewrite a video already sent.
- Yasser-only first rollout. Maher selection, audio, partitioning, and rendering remain unchanged.
- Preserve the existing short Yasser inter-ayah silence and timestamp verification.
- No Cron trigger, Telegram send, auto-publish, or production-branch write as part of development.

## Boundary source and confidence

A verse-count window or audio-duration limit is not a semantic boundary.

Ruku metadata can be used as a structural reference, but must not be treated as a perfect meaning boundary: published conventions differ (for example, 556 vs 558 rukus), and a ruku can be too broad for a short-form passage. Quran Foundation documents 558 rukus and exposes verse mappings; this is useful metadata, not a religious ruling or proof that every ruku is a self-contained meaning unit.

Therefore the engine must use a versioned, human-reviewed passage-boundary manifest. Candidate boundaries may be informed by:
1. Quranic structure (surah, ruku, and other documented divisions);
2. trusted tafsir/context references for the transition and completion of the passage;
3. explicit review of the exact Arabic ayah range and Saheeh International translation.

No model-generated semantic guess may be promoted automatically. Every approved boundary must carry its source/provenance, reviewer status, and a concise rationale. Unreviewed ranges are not eligible as semantic boundaries.

## Selection algorithm

1. Read the next untouched ayah from delivery history.
2. Find the next approved passage boundary range that starts exactly at that ayah.
3. Include the entire approved range, even when it exceeds the former 45-second preferred target or 60-second hard cap.
4. If a passage is longer than a platform/export safety limit, do not cut it at an arbitrary ayah. Defer the whole passage or split only at another independently reviewed complete-passage boundary.
5. If no reviewed boundary exists, fail closed: do not invent a boundary. Keep the candidate pending for review rather than reverting silently to duration-based cuts.
6. Validate contiguous verse numbers, exact source-text/audio mapping, no overlap with delivery/deferred ledgers, and a complete ending before render.
7. Record the selected boundary ID and manifest version in the video manifest and delivery history.

## First regression case: Surah Al-Fajr 89:27–30

The previous delivery sequence was reported as 89:21–27 followed by 89:28–30. The final passage 89:27–30 is connected as one address and response; separating 89:27 from 89:28–30 made the two clips feel incomplete.

For future untouched content, the manifest must keep 89:27–30 together as one complete passage. The already delivered 89:27 and 89:28–30 must not be re-sent merely to make the old sequence look cleaner. This case is a regression fixture, not permission to reuse delivered ayahs.

## Duration policy

- Remove duration as a semantic cutting criterion for Yasser.
- Keep a configurable operational/export safety ceiling only as a transport/render constraint, never as permission to cut meaning.
- If the complete passage exceeds that ceiling, defer it intact or use a separately reviewed internal boundary.
- Log estimated and actual duration, chosen passage boundary, and any deferral reason.

## Implementation progress\n\n- Added `src/quran_passage_boundaries.py` with strict manifest validation and exact-start selection. It accepts only `approved` entries with reviewer/date/source provenance, rejects overlapping ranges, and refuses any passage intersecting delivered/deferred ayahs. Missing coverage raises a pending-review error; there is no duration fallback in this module.\n- Added `data/quran_passage_boundaries.yasser.json` with an intentionally empty `passages` list. No Quran passage is being declared approved without review.\n- Added isolated unit tests in `tests/test_quran_passage_boundaries.py`, including a 89:27–30 fixture. The fixture is not placed in the live manifest and does not authorize re-delivery.\n- Connected the Yasser audio-preparation path to the manifest: it now requires an approved boundary starting exactly at the candidate's next untouched ayah, verifies the full range exists in the source candidate, and records the boundary ID/version in the report. Missing review coverage is deferred before any audio work; there is no duration-based fallback.\n- Yasser extraction now processes the complete approved range without the former 60-second preparation cap; it bypasses the shared duration partitioner and keeps the whole reviewed passage in one audio item. Maher still uses the original shared partitioner and duration rules.\n- Added an integration test proving a missing boundary is deferred before Yasser audio extraction. Existing and new tests have not been executed yet.\n- Remaining work: inspect downstream render/video constraints and ensure they do not silently split or reject long Yasser passages; validate the complete delivery-history/deferred-ledger interaction; populate a small, independently reviewed manifest before any production rollout. No Cron run, render, Telegram send, or production-branch write occurred.\n\n## Rollout gates

1. Add the manifest schema and validator on this feature branch.
2. Add tests for exact contiguous ranges, no duplicates/skips, no unreviewed boundary use, long-passage handling, and the 89:27–30 fixture.
3. Review a small set of real surah passages with source citations before expanding coverage.
4. Run offline tests only; inspect generated selection manifests without rendering or sending.
5. Open a PR for review. Do not merge or run Cron until explicitly approved.

## Remaining rollout gaps

- Review and approve a small initial set of real semantic ranges with trusted tafsir/context sources; do not auto-populate the manifest.
- Add independently reviewed real ranges to the manifest before any production rollout; the manifest is currently empty, so merging as-is would block Yasser selection.
- Consider adding explicit whole-passage deferral/retry handling when the complete passage cannot fit Telegram's 50 MiB cap. Current behavior is safe (hard failure, no split/truncation/send) but not graceful.
- Confirm long-video Telegram delivery end-to-end only after the user approves the PR and the reviewed manifest has valid entries. CI and static path review do not prove a live send; no live test send is part of this PR.
- The separate generic manifest renderer still has its own duration limits; the scheduled Quran batch workflow uses `render_quran_review_previews.py`. Do not route semantic Yasser passages through the generic renderer until its metadata path is separately adapted.
