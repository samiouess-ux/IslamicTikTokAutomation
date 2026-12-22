# Cinematic Background & TikTok Growth — Project Status

Last updated: 2026-12-22

## Scope
This is an isolated improvement branch based on `feature/telegram-review-notifications`.

Allowed work:
- Replace the current visual background set with a curated, realistic, cinematic nature library (Style A: calm, natural, subtle epic touches).
- Improve scene selection so backgrounds fit the broad meaning and mood of the surah/ayahs without literal depictions of the unseen.
- Improve natural exposure, lighting and restrained cinematic grading; avoid excessive darkening and any black translucent text panel.
- Improve TikTok caption and hashtag generation: accurate surah/ayah reference, short honest description, exactly 3 Arabic hashtags and 2 English hashtags, varied without clickbait.

## Protected production behaviour — do not change
- Quran Arabic text, Saheeh International English translation, ayah order and integrity.
- Maher Al-Muaiqly and Yasser Al-Dosari reciters, audio assets, recitation timing, pauses, synchronization and segmentation.
- Daily production schedule, Telegram delivery/review bot, Cron configuration and workflow behaviour.
- Manual TikTok publishing; no automatic publishing.
- `main` and the original production branch.

No merge into the production branch without explicit user approval.

## Baseline / initial inspection
- New branch: `feature/cinematic-background-growth`.
- Base branch: `feature/telegram-review-notifications`.
- Existing components found during initial repository inspection include:
  - `src/background_library.py`
  - `src/background_rotation.py`
  - `src/background_mixed_renderer.py`
  - `src/render_video_scenes.py`
  - `src/quran_social_caption.py`
  - `src/hashtag_strategy.py`
  - `src/quran_social_history.py`
  - `data/background_candidates.json`
  - `data/background_photos_manifest.json`
- Existing social-copy tests include checks for five hashtags, 3 Arabic + 2 English, rotation, theme-aware captions and reciter-specific metadata. These are baseline tests, not proof of current production behaviour.
- Initial inspection raised review items: confirm which renderer the scheduled production workflow actually invokes; inspect how background rotation is wired into that path; inspect dark overlay/brightness treatment; inspect generated caption wording and hashtag output. These are audit leads, not yet verified production defects.

## Current state
- Documentation checkpoint only. No renderer, caption, background, audio, Quran, schedule, Telegram or workflow code has been changed on this branch.
- No tests have been run as part of this improvement work.
- No production behaviour has been changed or claimed fixed.

## Next step
Trace the exact scheduled workflow entry point and its renderer call chain. Then map the background and social-caption modules to that real path before proposing minimal, reversible edits. Record test commands and results here and in `DEVELOPMENT_LOG.md`.


## 2026-12-22 — Renderer and visual-path audit
- Confirmed `.github/workflows/render-manifest-video.yml` is a workflow_dispatch entry point. Its defaults enable both `use_photo_backgrounds` and `use_background_rotation`; the render step invokes `src/render_video_scenes.py`. External Cron dispatch configuration still needs confirmation from the actual dispatch request/run inputs; do not assume defaults are what Cron sends.
- Confirmed the renderer's photo-background path loads `data/background_candidates.json` and `data/background_photos_manifest.json`, then calls `src/background_mixed_renderer.py`. The mixed renderer selects one asset per verse scene, rotates deterministically and prefers alternating media types.
- Confirmed the current mixed renderer does not use verse text or scene meaning to select assets. Existing `infer_background_tags` / `select_photo_for_scene` helpers are not used by this production path. This is a concrete gap against the requested meaning-aware selection.
- The video catalog currently contains 32 candidates, 31 marked approved and user-approved in the inspected JSON. The photo manifest lists 75 approved photo IDs; actual eligibility still depends on local downloaded files and image verification at runtime.
- Confirmed `create_arabic_overlay` paints a full-frame tint and a large dark translucent rounded panel behind the Quran layout. This conflicts with the requested natural footage visibility and no dark translucent panel.
- Confirmed `quran_social_caption.py` still inserts rotating promotional hook and CTA sentences into captions, despite the agreed direction to remove marketing-style hooks/CTAs. It also adds Yasser attribution conditionally. Hashtags are assembled as 3 Arabic + 2 English.
- No code changes made. No render, Cron, Telegram send, or production workflow triggered. No audio/Quran/timing path changed.

## Next audit items before edits
- Inspect actual Cron dispatch configuration / latest production workflow run inputs to verify the flags and manifest selection it sends.
- Inspect complete caption serialization and history writer/tests to plan a safe hook/CTA removal without breaking schema contracts.
- Inspect current approved asset tags, visual samples and image quality before defining the replacement/curation criteria. Do not mark a visual library as replaced until the assets are actually curated and verified.


## 2026-12-22 — Engine baseline synchronization
- Compared `feature/cinematic-background-growth` against `feature/telegram-review-notifications` and found the cinematic branch was 6 commits behind and 4 commits ahead; its own changes were the two scope/status documentation files.
- Opened and merged PR #28 with `feature/telegram-review-notifications` as the source and `feature/cinematic-background-growth` as the target. Merge commit: `e58c9c6b300bd8228e28f96661298b62d9123266`.
- Re-compared after merge: cinematic branch is 0 commits behind the original production branch and 5 commits ahead (the merge plus its documentation-only history). The comparison lists only `CINEMATIC_GROWTH_STATUS.md` and `DEVELOPMENT_LOG.md` as branch-specific files.
- Confirmed both cinematic status/log documents remain present after synchronization.
- The original production branch was the PR source and was not modified by this merge. `main` was not targeted.
- No code, renderer, Quran text, translation, reciter/audio, timing, segmentation, schedule, Telegram, Cron, or workflow changes were made. No tests, renders, Cron dispatches, Telegram sends, or publishing were run.
- Next: resume the documented read-only audit on the synchronized branch, then write a minimal visual-only implementation plan before any code edits.


## 2026-12-22 — Background engine implementation checkpoint

### Implemented on this branch
- Replaced rotation-only mixed-background choice with deterministic, scene-aware selection using the Arabic verse text and Saheeh International English meaning already present in each timed scene.
- Added broad visual theme inference for water, mountains, forest, nature, sky, desert, night and mosque/architecture; asset metadata is normalized from approved catalog categories, descriptions and photo tags.
- Selection prioritizes semantic relevance, then media-type alternation and deterministic rotation; recent IDs remain excluded while fresh eligible assets exist.
- Applied a restrained natural cinematic grade consistently to photo and video clips (slight contrast/saturation lift and minimal positive brightness; no aggressive darkening).
- Added regression tests for mountain- and water-related scene matching, deterministic selection and scene metadata validation.
- Added a dedicated branch-only GitHub Actions workflow for background tests. It does not render videos, send Telegram messages, publish, or alter production workflows.

### Scope protection
- Changes are limited to `src/background_mixed_renderer.py`, its background renderer tests, and the new isolated test workflow, plus this documentation.
- No Quran text, translations, reciter/audio assets, timing, synchronization, segmentation, daily scheduler, Telegram bot, Cron configuration, or production branch code was changed.
- No workflow dispatch, render, Telegram send, or publishing was triggered by this implementation.

### Verification status
- Automated test workflow passed on commit `02ddabceffe8e68b1846c562c93fc34625632b15`: 17 tests passed (6 mixed-renderer, 2 library, 9 rotation). An initial run exposed a missing `re` import; the issue was corrected and the subsequent run passed.
- No rendered MP4 has yet been visually reviewed. The final visual result is therefore not yet approved.

### Next
- Inspect the branch-only test run and fix any failures on this branch.
- After tests pass, inspect representative generated frames from a branch-only review render before considering the background engine complete.


## Test result update — 2026-12-22
- Dedicated GitHub Actions run: #5, success.
- Run URL: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/51141898709
- Passed: 6 mixed-renderer tests, 2 background-library tests, 9 background-rotation tests (17 total).
- Earlier automatic runs failed because the first implementation commit omitted the `re` import; the failing job log was inspected, the import and Arabic diacritic regex were corrected in commit `02ddabceffe8e68b1846c562c93fc34625632b15`, and the new run passed.
- This verifies the targeted Python selection/library/rotation tests only; it does not verify visual quality in a rendered MP4 or any production workflow.


## 2026-12-22 — Mood-aware selection and diagnostics checkpoint

- Extended scene matching beyond literal landscape words to broad moods derived from the verse text: calm/mercy, hope/guidance, solemnity/judgment and gratitude.
- Asset metadata now recognizes corresponding visual qualities such as serene/peaceful, dawn/golden light, dramatic/storm and lush/garden. This selects evocative landscapes rather than literal depictions of unseen matters.
- Added `build/background_match_report.json` per render, listing scene themes, selected asset, media type, matched themes and whether selection used meaning matching or natural fallback. The report is included in the review artifact.
- Added regression coverage for mercy/calm and judgment/solemn mood matching, plus report generation.
- Latest branch-only Actions run #12 passed on `b4181494403a6d84a1b15a32e8516bed7ea6d607`: 8 mixed-renderer tests + 2 library tests + 9 rotation tests = 19 passed.
- Confirmed the production branch still has the original `src/render_video_scenes.py` blob SHA `d1279099fc2da98f47246e0368dec6ac1dd643a3`; the development branch has the identical SHA. The render workflow differs only by including the new diagnostic JSON in its review artifact.
- Branch comparison: development branch 0 commits behind; all ahead changes are isolated to the background-development branch of `feature/telegram-review-notifications`; branch-specific files are the background matcher implementation, its tests, background-only test workflow, review artifact report path, and project logs/status.
- No production render, Cron, Telegram send, or publishing has been triggered. No final MP4 has yet been visually reviewed.


## 2026-12-22 — Full approved library verification

- Added integration tests against the real repository assets, not only temporary fixtures.
- Verified all 75 allowlisted photo files are present, readable by Pillow and meet the renderer's size/dimension checks.
- Verified the combined production-eligible background library loads exactly 75 photos + 27 approved, verified 9:16 videos = 102 eligible assets, with unique IDs.
- Latest relevant branch-only workflow run #18 succeeded on `30e0b1ecc999a8caf8f1b73d285ac165dce9d9c7`: 21 tests passed (8 mixed-renderer, 3 library, 10 rotation).
- CI now runs only when background code/tests/catalogs or its own workflow change, and uses a concurrency group to cancel obsolete runs.
- This is still code/library verification, not a visual MP4 approval. No render, Telegram delivery, Cron or publishing has been triggered.


## Final branch isolation check — 2026-12-22
- Current compare: `feature/cinematic-background-growth` is 0 commits behind `feature/telegram-review-notifications`; the extra commits belong only to the isolated development branch.
- The original production branch head remains `479ca8ca531e95c99f2910f638b3aec09ee838cf`; only the development branch received the documented background work.
- The original branch was not advanced or modified. The renderer entry point `src/render_video_scenes.py` is byte-identical between the two branches.
- Branch-only changes remain confined to the mixed background renderer, its focused tests, background-specific test workflow, review artifact inclusion of the match report, and project documentation.
- Latest verified background test run #18 succeeded with 21 tests. No visual MP4 review, production render, Cron, Telegram send, or publishing has been run.
