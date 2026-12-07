# Yasser CTC diagnostic log

## 2026-12-07 — Quran-wide alignment review and regression coverage

- Repository: `samiouess-ux/IslamicTikTokAutomation`
- Active branch: `diagnostics/yasser-onnx-arabic-aligner`
- Follow-up diagnostic fix commit: `84db233f41e72579572d780fa15ad8cd0c92fb08`
- Diagnostic Telegram-guard completion commit: `e9f8bd5f6aa8ec99c9a2f18d078c0b02600f2a69`
- Isolated regression workflow commits: `ca2bacea25b0ae73a3e0736a850c1a863812f06e`, `d9f05ea8fc9f9733cf3b2beceda29ede876e676b`
- Test implementation commit: `dcbd762cb203690c41c7c92f858a9e051df33495`
- Isolated test workflow commit: `e1777eda4dd08682b1e17aa0b3dfaea6c8e9fe89`
- CTC test run: [GitHub Actions run 47773706113](https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/47773706113) — completed successfully; all four tests passed:
  - `test_viterbi_maps_two_words_and_separator`
  - `test_repeated_character_requires_blank_transition`
  - `test_quranic_small_waw_and_alif_wasla_are_normalized_for_model_only`
  - `test_unknown_character_fails_closed`
- The orthography normalization affects only acoustic-model input. Canonical Uthmani display text remains unchanged.
- The Yasser audio preparation path in `src/prepare_quran_review_batch_audio.py` is generic by surah/ayah. Quran Foundation timestamps are used only to bound a search crop; the target's complete canonical Hafs words plus up to six preceding and six following words are aligned against Yasser's own chapter recording. First/last target-word confidence must each be at least 0.60, target words must be ordered and non-overlapping with neighboring ayahs, and extracted MP3 duration is probed before selection.
- If a next ayah's CTC boundary cannot be established after a verified contiguous prefix has been prepared, that ayah and the remaining suffix are deferred intact. The existing shared `partition_contiguous_ayahs()` receives only the verified Yasser prefix; its implementation and Maher's preparation path are unchanged. The preferred part target is 45 seconds and the hard ceiling is 60 seconds. Complete ayahs are never cut to meet the limit.
- The renderer in `src/render_quran_review_previews.py` uses independently aligned Yasser word events for multi-chunk ayah display. Strict validation checks complete word coverage, canonical order (including valid recitation backtracks), timing bounds, confidence, and that every display chunk is heard. If alignment is rejected, the complete ayah and translation remain visible for the full audio; no proportional timing is guessed.
- Review-only end-to-end run #828 (`47766703450`) completed and the user reviewed the preview. That run demonstrated the verified 59:2 prefix and safely deferred 59:3 when its boundary confidence was below threshold; it does not prove every ayah has been end-to-end validated.
- No manual per-surah test campaign is required to claim the implementation is generic. The focused tests cover the CTC algorithm and normalization; strict runtime checks and the complete-ayah fallback remain the safety net for unseen Quran text/audio cases.
- No production branch, `main`, Maher path, shared partition function, Cron, Telegram bot/secrets/delivery, or TikTok publishing was changed or invoked during this review.
- Edge-case fix on this diagnostic branch: any CTC boundary exception (including ValueError from an unsupported model transcript token) now defers the unresolved ayah and suffix when a verified contiguous prefix already exists; with no verified prefix, the error still fails closed. The focused regression passed in [GitHub Actions run 47780250440](https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/47780250440): `test_defers_next_ayah_when_ctc_raises_value_error_after_verified_prefix` (1/1), alongside the four CTC tests (4/4).
- Workflow safety fix: Telegram reservation, send, delivery-history, sync, and failure-notification steps now explicitly exclude this diagnostic branch, including manual workflow_dispatch. The current workflow file was rechecked: all six Telegram-related conditions include the diagnostic-branch exclusion. Push-triggered diagnostic runs remain render/artifact-only.
- These changes are isolated to the diagnostic branch. A push will trigger its configured diagnostic validation/render workflow; no manual Telegram dispatch is required.
