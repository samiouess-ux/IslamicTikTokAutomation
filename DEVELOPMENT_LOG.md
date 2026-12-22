# Development Log — Cinematic Background & TikTok Growth

## 2026-12-22 — Branch and baseline checkpoint
- Created `feature/cinematic-background-growth` from `feature/telegram-review-notifications`.
- Confirmed task scope: visual background library/selection/lighting plus caption and hashtag quality only.
- Explicitly protected Quran text, translation, reciters, audio, timing, synchronization, segmentation, Telegram, Cron, scheduled production and `main`.
- Inspected the repository tree and the following existing modules/manifests: background library/rotation/renderers, social caption and hashtag modules, social history, sample video manifest and social-caption tests.
- Found that background and social-copy systems already exist. Do not rebuild them without first tracing and evaluating their actual use.
- Audit questions to resolve:
  1. Which workflow is the real scheduled production entry point?
  2. Which renderer does it call, and which renderer is actually used for daily output?
  3. Is background rotation connected to that exact production path?
  4. Where are exposure, darkening and text overlays applied?
  5. What caption and hashtag output is actually generated and delivered?
- One initial workflow-directory listing did not show an obvious daily scheduler by filename. This is not evidence that the scheduler is absent; trace workflow references and dispatch paths rather than guessing.
- No code changes made. No tests run. No production workflow triggered. No commit to the original branch or `main`.
- Next action: trace workflow entry points and call graph, then document exact files to change and protect before implementation.


## 2026-12-22 — Renderer and visual-path audit
- Read `.github/workflows/render-manifest-video.yml`: it is manually dispatched and calls `src/render_video_scenes.py`; its declared defaults enable photo backgrounds and background rotation. Actual external Cron-supplied inputs remain unverified.
- Traced renderer to `src/background_library.py` and `src/background_mixed_renderer.py` for the photo path.
- Found that the active mixed renderer rotates assets per verse scene and alternates media types where possible, but currently does not match assets to the meaning/text of each verse. The older keyword-matching helpers in `render_video_scenes.py` are not called by this mixed path.
- Catalog inspection: 32 video candidates, 31 marked approved/user-approved; photo manifest contains 75 approved IDs. Local-file verification is still performed at runtime.
- Found the Arabic overlay adds both a full-frame dark tint and a large dark translucent rounded panel. This is a clear visual mismatch with the agreed no-dark-panel requirement.
- Found the caption generator still injects rotating hook/CTA phrases and conditionally adds Yasser reciter attribution. It currently creates 3 Arabic and 2 English hashtags. Caption history tracks hook/CTA IDs, so schema/tests must be checked before safe removal.
- No code changed; no tests or render runs; no Cron/Telegram actions; production branch and `main` untouched.
- Next: verify the external Cron dispatch inputs and latest workflow run; inspect caption history/tests and approved asset quality; then document a minimal, reversible edit plan before implementation.


## 2026-12-22 — Engine baseline synchronization
- Compared `feature/cinematic-background-growth` against `feature/telegram-review-notifications` and found the cinematic branch was 6 commits behind and 4 commits ahead; its own changes were the two scope/status documentation files.
- Opened and merged PR #28 with `feature/telegram-review-notifications` as the source and `feature/cinematic-background-growth` as the target. Merge commit: `e58c9c6b300bd8228e28f96661298b62d9123266`.
- Re-compared after merge: cinematic branch is 0 commits behind the original production branch and 5 commits ahead (the merge plus its documentation-only history). The comparison lists only `CINEMATIC_GROWTH_STATUS.md` and `DEVELOPMENT_LOG.md` as branch-specific files.
- Confirmed both cinematic status/log documents remain present after synchronization.
- The original production branch was the PR source and was not modified by this merge. `main` was not targeted.
- No code, renderer, Quran text, translation, reciter/audio, timing, segmentation, schedule, Telegram, Cron, or workflow changes were made. No tests, renders, Cron dispatches, Telegram sends, or publishing were run.
- Next: resume the documented read-only audit on the synchronized branch, then write a minimal visual-only implementation plan before any code edits.


## 2026-12-22 — Meaning-aware cinematic background implementation

- Implemented meaning-aware scene selection in `src/background_mixed_renderer.py`. The selector reads the scene's existing Arabic and Saheeh English verse strings, infers broad visual themes, and ranks only assets already admitted by the approved library.
- Added metadata normalization for video catalog categories/descriptions and photo tags/descriptions. No new asset was marked approved and no catalog approval state was changed.
- Preserved deterministic rotation and media-type variety as tie-breakers; recent assets are avoided while fresh eligible assets remain.
- Added a restrained natural grade to both still-photo and video preparation filters. The adjustment is deliberately mild and does not modify the text/overlay path.
- Added tests for mountain and water semantic matching, deterministic results, and scene metadata count validation.
- Added `.github/workflows/cinematic-background-tests.yml`, scoped only to pushes on `feature/cinematic-background-growth` and manual dispatch. It runs background-specific tests only; it has no render, Telegram or publishing steps.
- Commits:
  - `a8b3b44bfd311b7a6d58d172a21da28b313eafea` — meaning-aware selection and restrained cinematic grading.
  - `751351f47e08210dc9e19aeaad6f072227728629` — semantic-selection regression tests.
  - `19f34eb9d26909fa84c6b8770756a769f03adc1b` — isolated background test workflow.
  - `8899e8565b34a698d44541d7fdbad6e061c4a1e5` — robust unittest discovery commands.
- Test execution result: pending; must be read from GitHub Actions before declaring success.
- No video render or visual review performed yet.
- Production branch, `main`, Quran/audio/timing/sync/segmentation, Telegram, Cron and scheduled workflow were not changed or triggered.


## 2026-12-22 — Test failure diagnosis and correction

- Inspected failed branch-only Actions job logs rather than assuming the tests passed.
- The first implementation run failed at module import because `re` was not imported before compiling the Arabic diacritic regex. Corrected the missing import and the regex in commit `02ddabceffe8e68b1846c562c93fc34625632b15`.
- Re-ran the branch-only workflow. Run #5 completed successfully: 6 mixed-renderer tests, 2 library tests and 9 rotation tests passed (17 total).
- The test workflow performs no rendering, Telegram delivery or publishing. Visual review remains outstanding.


## 2026-12-22 — Mood matching and selection diagnostics

- Added broad mood matching for mercy/calm, hope/guidance, solemn/judgment and gratitude, using Arabic and Saheeh International English already present in the scene manifest.
- Added visual mood recognition from approved asset descriptions/categories/tags; the system uses nature/landscape imagery as evocative context and avoids literal depictions of unseen matters.
- Added a per-render `build/background_match_report.json` with scene themes, selected asset ID/type, matched themes and fallback mode. Added it to the review artifact without changing delivery or publishing.
- Added tests for mood-based selection and report creation.
- Latest branch-only test run #12 succeeded: 19 tests passed (8 mixed renderer, 2 library, 9 rotation). Run: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/51142382931
- Verified production branch protection by comparing exact file blobs: `src/render_video_scenes.py` is byte-identical on both branches; the only render-workflow change on the development branch is uploading the background match report alongside the review MP4/caption.
- Development branch is 0 behind; its additional commits are isolated development work of the original production branch. No merge into production, Cron dispatch, Telegram delivery or publishing occurred.
- Visual approval is still pending; automated tests validate selection logic and renderer integration, not the final aesthetic appearance.


## 2026-12-22 — Full approved asset inventory verification

- Added repository-level integration checks for the real photo and video catalogs.
- Verified all 75 approved photo IDs have matching repository files and all pass Pillow file verification and minimum-dimension checks.
- Verified the live eligible library loads 75 photos and 27 approved, verified 9:16 videos (102 total) with globally unique asset IDs.
- Latest branch-only GitHub Actions run #18 succeeded: 21 tests passed (8 mixed-renderer, 3 library, 10 rotation). Run: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/51142815600
- Tightened branch test workflow triggers to relevant background files/catalogs and added concurrency so obsolete branch test runs are cancelled.
- No production branch, Quran/audio/timing/sync/segmentation, Telegram, Cron, or publishing changes were made. No render was triggered.


## Final isolation verification — 2026-12-22
- Compared the live branch refs again: development branch is 0 behind / 29 ahead of the original production branch.
- Original production branch head is unchanged at `479ca8ca531e95c99f2910f638b3aec09ee838cf`; no commit was made to it.
- Confirmed `src/render_video_scenes.py` remains byte-identical across both branches.
- Latest relevant branch-only test workflow run #18 passed all 21 tests. No video render, Cron dispatch, Telegram send or publishing was triggered.


## 2026-12-22 — Arabic matching hardening and false-positive prevention
- Normalized Arabic diacritics, tatweel, Uthmani alef forms and alif maqsura for matching only; original verse strings are untouched.
- Changed asset metadata matching to word boundaries. Added a regression test proving "wooden" does not incorrectly classify a Quran still-life photo as forest.
- Added Ash-Sharh 94:5–6 ease/relief mapping to hopeful scenery and a dedicated sunrise-selection test.
- Added truthful fallback ranking: when a scene has no matching approved asset, the selector prefers natural scenery and the report says `natural_fallback`, not `meaning_match`.
- Verified on branch-only Actions run #27: 24 tests passed (11 mixed-renderer, 3 library, 10 rotation). Later grouping work is verified separately below.

## 2026-12-22 — Three-shot background pacing
- Added `group_background_scenes` in `src/background_mixed_renderer.py`. The background reel now uses at most three adjacent verse groups per video, merging shared-theme neighbors first and then the shortest adjacent pair.
- Grouping preserves verse order and sums original scene durations exactly. It is used only for background preparation; original verse-by-verse overlays and audio timing remain untouched.
- Added tests for the three-shot cap, verse-order preservation, duration preservation and unchanged short videos.
- Latest branch-only Actions run #29 succeeded: 26 tests passed (13 mixed-renderer, 3 library, 10 rotation). Run: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/51144385100

## 2026-12-22 — Review safety and final branch isolation
- Set `send_to_telegram` default to false in the development branch's manual review workflow. Telegram send requires explicit opt-in; TikTok remains manual.
- Rechecked branch compare: development branch is 0 commits behind the original production branch. Original branch head remains `479ca8ca531e95c99f2910f638b3aec09ee838cf`.
- Confirmed `src/render_video_scenes.py` is byte-identical between production and development branches; visual grouping is contained in the isolated background renderer.
- Current development branch head at this checkpoint: `0460058a00bf648857882edbaf418abcf3345a6b`.
- No render MP4, production workflow, Cron, Telegram delivery or publishing was triggered. Visual approval remains outstanding.


## 2026-12-22 — Run #143 diagnosis and review-workflow correction
- User ran the manual review workflow on `feature/cinematic-background-growth`; run #143 failed.
- Read the GitHub job log. Failure was at manifest selection, not at background rendering: `USE_ROTATION=true`, reciter selected as Yasser, and the selector refused to repeat content because no eligible non-recent Quran manifest was available.
- All subsequent steps (Quran validation, audio preparation, render, MP4 verification, artifact upload and Telegram) were skipped.
- Corrected the development branch workflow's `use_rotation` input default to `false`, so a manual review run uses the explicitly selected reviewed manifest by default. The optional rotation feature remains available when intentionally enabled.
- Kept `use_background_rotation=true` and `send_to_telegram=false`; no Telegram, Cron or publishing action was triggered.
- Commit: `dbd85787d10aa27bb699da4bc11281f97c5cc9e8`.
- No changes to Quran text, audio, reciter logic, timing, segmentation, renderer, approved background library, production branch or `main`.
- Next: manually run the review workflow on this development branch with manifest `content/first_video.json`, manifest rotation off, background rotation on, Telegram off. Inspect MP4 and match report before claiming visual success.


## 2026-12-22 — Run 144 failure and workflow dependency repair
- Inspected GitHub Actions run `51147194927`: manifest selection and Quran reference structure validation passed; regression tests failed importing `tests/test_arabic_ctc_aligner.py` due to `ModuleNotFoundError: No module named 'numpy'`. The remaining render/audio/artifact steps were skipped.
- Repaired only the development review workflow: use Python 3.12 (avoids the runner's then-default Python 3.14) and install the test/runtime dependencies `numpy` and `onnxruntime` alongside existing `pillow` and `remotezip` before running unittest discovery.
- Commit: `3971abe6559574ea4384db2794c5ec9123895218`.
- No run was dispatched by the assistant. User must manually dispatch the workflow on `feature/cinematic-background-growth` with manifest `content/first_video.json`, `use_rotation=false`, `use_background_rotation=true`, and `send_to_telegram=false`. Await that result before claiming render success.


## 2026-12-22 — Run 145 render failure and Yasser timing handoff repair
- Run 145 (`51147833800`) passed Python 3.12 setup, dependencies, Quran snapshot validation, all regression tests, exact Arabic validation, KFGQPC archive checksum, and Yasser audio preparation. Render failed with `Yasser sample-exact scene timing is missing or incomplete.`
- Root cause: `src/render_video_scenes.py` requires `audio.scene_boundaries_seconds` for Yasser (one boundary per scene transition), but `src/prepare_yasser_manifest_audio.py` only emitted per-verse durations. The two verse clips are concatenated directly in FFmpeg, so preparation now records cumulative source-interval cut points and explicitly records zero inter-verse silence. Added tests for expected cumulative boundaries and invalid intervals.
- Commits: `99dd76300f53434034286bf58c807ba5c6ab8497` and `a2b4d41c1da76acfb9b566655ccbf2702d36172e`.
- Must run the workflow again and inspect the MP4 before declaring success. Telegram stays disabled; no production or Cron changes.
