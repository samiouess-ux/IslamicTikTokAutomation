# Yasser Short-Surah Replay — Implementation Plan

Status: isolated replay path is implemented through review-only rendering and reservation/history guards; execution tests and end-to-end preview remain unverified. No production workflow integration or Telegram delivery.

## User-approved scope

Prepare a separate Yasser Al-Dosari (Hafs) replay rotation for these 13 complete short surahs previously completed by Maher:

| Surah | Name | Ayahs |
|---:|---|---:|
| 97 | Al-Qadr | 5 |
| 99 | Az-Zalzalah | 8 |
| 101 | Al-Qari'ah | 11 |
| 103 | Al-Asr | 3 |
| 105 | Al-Fil | 5 |
| 106 | Quraysh | 4 |
| 108 | Al-Kawthar | 3 |
| 109 | Al-Kafirun | 6 |
| 110 | An-Nasr | 3 |
| 111 | Al-Masad | 5 |
| 112 | Al-Ikhlas | 4 |
| 113 | Al-Falaq | 5 |
| 114 | An-Nas | 6 |

Each replay must contain the entire surah from ayah 1 through its final ayah. Never split a short surah or change, omit, reorder, or repeat Quran text.

Exclude 107 Al-Ma'un because Yasser already delivered 107:1. Preserve that Yasser delivery and do not resend it. Do not include 89 Al-Fajr: its delivery history is split between reciters and it is not in the 13-surah approval.

## Required history semantics

The current data/quran_delivery_history.json contains:
- a combined ayah_references union used by legacy duplicate guards;
- per-delivery selected_reciter and ayah_references records.

A replay implementation must retain the combined union as an audit record, but duplicate eligibility must be reciter-aware:
- Yasser replay eligibility is checked against Yasser's confirmed delivery references, not Maher's.
- Maher's existing duplicate protection remains unchanged.
- A Yasser-delivered ayah remains blocked for Yasser.
- Never erase, rewrite, or relabel Maher's prior delivery records.
- Legacy deliveries missing selected_reciter must be treated conservatively as Maher (the historical default), not as Yasser.
- Aggregate references that cannot be attributed to a delivery record remain blocked for every reciter.

The same reciter-aware rule must be applied consistently in batch selection, reservation, finalization, and confirmed-pending reconciliation. Updating only the batch builder is unsafe because reserve_attempt and record_delivery currently reject any reference in the combined union.

## Whole-surah audio rule

The existing Yasser audio preparation requires an approved semantic passage manifest. This replay exception must be narrowly scoped to an explicit allowlist of the 13 surah numbers above and validate that the candidate is exactly the complete surah (1..final ayah) using the joined Quran catalog. It must not weaken semantic-boundary review for any other Yasser candidate.

The replay path may prepare the complete surah without the ordinary clip duration cap; it must not truncate or divide it. If source audio, exact ayah timing, or Telegram transport limits prevent a complete safe delivery, defer the whole surah and preserve it for later. Never fall back to a partial suffix.

## Safety and release gates

- Work only on feat/yasser-short-surah-replay.
- Do not edit main or feature/telegram-review-notifications.
- Do not modify Cron, secrets, the original Telegram bot, or scheduled production workflow behavior.
- Build a review-only preview first; keep telegram_delivery=false and auto_publish=false.
- Add tests for cross-reciter replay, same-reciter duplicate rejection, 107:1 exclusion, complete-surah validation, no partial delivery, and unchanged Maher behavior.
- Before any production integration or Telegram send, show the user the exact preview and request explicit approval.

## Implementation order

1. Add a reciter-specific history helper with conservative legacy handling.
2. Build a dedicated batch selector for the exact 13 complete surahs.
3. Apply replay eligibility consistently to audio preparation, reservation, finalization, and pending reconciliation.
4. Add the narrowly scoped Yasser audio-preparation exception for complete surahs only.
5. Add regression coverage for replay audio preparation, multi-preview rendering, reservation, finalization, and pending reconciliation. The dedicated GitHub Actions workflow exists, but no run has yet been observed; do not claim tests passed.
6. Run the isolated suite, build all eligible candidates (target count 13), prepare complete Yasser audio, and render every eligible replay preview. Inspect all results before presenting them. Do not merge or send without a separate user approval.


## Current isolated implementation notes

- `src/reciter_delivery_history.py` implements per-reciter duplicate eligibility while preserving the aggregate history union.
- `src/build_yasser_short_surah_replay.py` builds only the 13 allowlisted full-surah candidates from the joined catalog; it keeps review and delivery gates closed.
- `src/prepare_quran_review_batch_audio.py` has an explicit `--yasser-short-surah-replay` switch. It requires Yasser, the exact batch marker/version, exact 1..final-ayah references, and a complete allowlisted surah. It retains the whole passage regardless of duration; if one candidate is deferred, other prepared candidates remain available.
- `src/render_quran_review_previews.py` accepts only the matching replay markers and full-surah sequence, renders every eligible candidate, and creates a compact 360x640 review copy with the complete original MP3 stream. The temporary full-resolution intermediate is removed after conversion. Replay preview rendering is not blocked by Telegram's 50 MiB limit; any later final-delivery transport check must still defer the whole surah rather than split it.
- `src/quran_delivery_attempt.py` and `src/record_quran_delivery.py` carry the replay marker through reservation, finalization, direct history recording, and confirmed-pending reconciliation. Replay is allowed only for Yasser and the exact allowlist; Maher's existing duplicate guard remains unchanged.
- Tests were added for replay batch selection, reciter-aware history, complete audio preparation, all-candidate replay rendering, recording, reservation, and reconciliation.
- `.github/workflows/yasser-short-surah-replay-previews.yml` builds the full source catalogs, selects all 13 eligible surahs, prepares Yasser audio, renders compact previews, uploads them as a temporary artifact with a one-day retention, and removes generated media from the runner workspace. It contains no Telegram send, reservation, history write, TikTok publish, Cron, or production workflow steps.
- The isolated safety test workflow passed on the current branch (run `48145713182`); it compiles the replay modules and runs the replay/regression test suite. A separate full preview-generation workflow is currently running (run `48145713170`); do not claim previews exist until that run completes and its artifact is verified.
- No video has been sent. The replay path is not connected to Cron or the production scheduled workflow.
