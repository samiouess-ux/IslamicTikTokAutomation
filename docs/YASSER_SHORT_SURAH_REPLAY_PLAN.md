# Yasser Short-Surah Replay — Implementation Plan

Status: design only; not wired into selection, audio preparation, rendering, Telegram, or production.

## User-approved scope

Prepare a separate Yasser Al-Dosari (Hafs) replay rotation for these 13 complete short surahs previously completed by Maher:

97 Al-Qadr; 99 Az-Zalzalah; 101 Al-Qari'ah; 103 Al-Asr; 105 Al-Fil; 106 Quraysh; 108 Al-Kawthar; 109 An-Nasr; 110 Al-Masad; 111 Al-Ikhlas; 112 Al-Falaq; 113 An-Nas.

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
2. Apply it to builder, reservation, finalization, and pending reconciliation; retain the aggregate audit union.
3. Add a dedicated replay batch mode limited to the 13 approved surahs and full-surah ranges.
4. Add the narrowly scoped Yasser audio-preparation exception for complete surahs only.
5. Add regression tests and run the full existing Quran test suite.
6. Produce review-only previews. Do not merge or send without a separate user approval.
