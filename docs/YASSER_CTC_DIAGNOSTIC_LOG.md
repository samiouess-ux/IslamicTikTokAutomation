# Yasser CTC diagnostic log

## 2026-12-07 — Quran-wide orthography regression coverage

- Repository: `samiouess-ux/IslamicTikTokAutomation`
- Active branch: `diagnostics/yasser-onnx-arabic-aligner`
- Test-only commit: `dcbd762cb203690c41c7c92f858a9e051df33495`
- Changed file: `tests/test_arabic_ctc_aligner.py`
- Added a focused regression test proving Quranic small waw (`ۥ`) and alif wasla (`ٱ`) are normalized to the acoustic model's ordinary waw/alif tokens by `_clean_words()`. This affects model input only; the canonical Uthmani display text is not rewritten.
- Existing CTC integration was inspected in `src/render_quran_review_previews.py`: Yasser CTC alignment is called for multi-chunk ayahs when `ENABLE_ARABIC_CTC_ALIGNER=1`; accepted word events feed the existing progressive display interval renderer. If alignment is invalid, the complete ayah fallback remains.
- The previous review-only run #828 (`47766703450`) completed successfully and its preview was reviewed by the user. This new unit test has **not** been executed yet. No new full inventory/render workflow was started because it would repeat expensive work without adding a new end-to-end validation target.
- No production branch, `main`, Maher path, shared `partition_contiguous_ayahs()`, Cron, Telegram bot/secrets/delivery, or TikTok publishing was changed or invoked.
- Next: run the focused CTC unit test in the isolated diagnostic environment, then rely on the existing generic CTC path and strict fail-closed fallback rather than manually testing every surah.
