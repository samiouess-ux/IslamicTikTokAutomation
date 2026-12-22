# Cinematic Background Growth — Current Project Status

Last updated: 2026-12-22

## Active branch and protection
- Development branch: `feature/cinematic-background-growth`
- Baseline branch: `feature/telegram-review-notifications`
- `main` and the original production branch must remain untouched.
- No merge into production without the user's explicit approval.

## Objective
Improve only the visual background system: realistic, cinematic nature scenes selected by the meaning/mood of the existing Quran verse text, with restrained natural grading and fewer distracting background changes.

## Protected behaviour
Do not change:
- Exact Arabic Quran text, Saheeh International English translation, verse order or wording.
- Maher Al-Muaiqly / Yasser Al-Dosari audio, audio files, timing, pauses, synchronization or verse segmentation.
- Daily schedule, production Cron, Telegram bot/delivery, or publishing.
- Existing verse-by-verse text overlays and their timing.
- Manual TikTok publishing; no automatic publishing.

## Implemented on the development branch
1. **Meaning-aware selection**
   - Reads the existing Arabic and Saheeh English text already attached to each timed verse scene.
   - Matches broad themes: water, mountains, forest, nature, sky, desert, night, architecture, calm/mercy, hope/guidance, solemnity and gratitude.
   - Normalizes Quranic Arabic diacritics, tatweel and common Uthmani/alef forms for matching only. It never rewrites the source text used for display or recitation.
   - Uses exact word-boundary matching for asset metadata to avoid substring false positives (for example, "wooden" is not treated as "wood"/forest).
   - When no asset actually matches a scene theme, it selects a natural fallback and reports it honestly as `natural_fallback`.

2. **Fewer, meaning-aware background changes**
   - Background-only scenes are grouped into at most **three** shots per video.
   - Adjacent verse scenes with overlapping themes are grouped first; if there is no overlap, the shortest neighboring duration pair is merged.
   - Verse order and total background duration are preserved. The renderer still creates and displays the original verse overlays individually at their original boundaries; audio and verse timing are not changed.

3. **Natural cinematic treatment and traceability**
   - Photos and videos receive the same restrained contrast/saturation/brightness treatment, with subtle photo zoom and soft crossfades.
   - Each render writes `build/background_match_report.json`, including verse numbers, scene themes, selected asset, media type, matched themes and semantic/fallback mode.
   - The report is included in the review artifact.

4. **Approved asset library**
   - Verified 75 approved photo files and 27 approved, download-verified 9:16 video assets: 102 eligible assets total.
   - No new asset was approved and no catalog approval state was changed.

5. **Review safety**
   - The manual review workflow's `send_to_telegram` input now defaults to `false` on this development branch. Telegram delivery requires an explicit opt-in.
   - TikTok publishing remains manual.

## Verification
- Latest branch-only GitHub Actions run: [#29 — success](https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/51144385100)
- **26 tests passed:** 13 mixed-renderer, 3 library, 10 rotation.
- Coverage includes meaning matching, Ash-Sharh 94:5–6 ease/relief, Uthmani Arabic normalization, metadata false-positive prevention, truthful fallback reporting, three-shot grouping, order/timing preservation, real approved-library inventory, and photo/video rendering integration.
- This verifies code and test fixtures. It does **not** yet verify the appearance of a complete Quran MP4.

## Branch isolation check
- Development branch is 0 commits behind the original production branch.
- Original production branch head remains `479ca8ca531e95c99f2910f638b3aec09ee838cf`.
- `src/render_video_scenes.py` remains byte-identical between the two branches; the background grouping happens inside the isolated mixed-background renderer.
- Branch-specific files are limited to:
  - `.github/workflows/cinematic-background-tests.yml`
  - `.github/workflows/render-manifest-video.yml` (review artifact + Telegram default false only)
  - `src/background_mixed_renderer.py`
  - `tests/test_background_library.py`
  - `tests/test_background_mixed_renderer.py`
  - `tests/test_background_rotation.py`
  - this status file and `DEVELOPMENT_LOG.md`

## Not yet done
- No complete review MP4 has been rendered and visually inspected after these changes.
- No production workflow, Cron, Telegram send, or publishing was triggered.
- The connected GitHub actions available in this session support repository reads/commits but do not expose workflow dispatch. A review render must be manually started from GitHub Actions on this development branch with `send_to_telegram=false`; do not use the production branch.
- Do not merge this branch until a review MP4 has been visually approved.


## 2026-12-22 — Manual review run #143 failure and safe default fix
- Inspected run #143 (run ID 51146278249) and its complete render job log.
- Failure occurred at **Select reviewed manifest (optional rotation)**, before Quran validation, audio preparation, video rendering, or artifact upload.
- Exact cause: workflow input `use_rotation` defaulted to `true`; selector reported: `No eligible non-recent quran manifest; refusing to repeat or invent content.`
- No MP4 was rendered, no artifact was produced, and Telegram delivery was skipped.
- Changed only the development branch workflow input default `use_rotation` from `true` to `false`. Manual review now uses the explicit reviewed manifest `content/first_video.json` by default; optional manifest rotation remains available if deliberately enabled.
- Background rotation remains enabled by default (`use_background_rotation=true`); Telegram remains disabled by default (`send_to_telegram=false`).
- This is a review-workflow input correction only. No Quran content, audio, reciter, timing, segmentation, renderer, background selection, Cron, production branch, or `main` changes.
- Workflow fix commit: `dbd85787d10aa27bb699da4bc11281f97c5cc9e8`.
- Next: run the manual review workflow on this branch with manifest `content/first_video.json`, `use_rotation=false`, `use_background_rotation=true`, and `send_to_telegram=false`; then inspect the resulting MP4 and background match report. No visual approval until that review.


## 2026-12-22 — Review workflow dependency fix
- Run 144 failed before rendering because the regression suite could not import `numpy` in the runner's Python 3.14 environment.
- Updated only `.github/workflows/render-manifest-video.yml` on `feature/cinematic-background-growth`: pin the review workflow to Python 3.12 via `actions/setup-python@v5` and install `pillow`, `remotezip`, `numpy`, and `onnxruntime` before tests.
- Workflow fix commit: `3971abe6559574ea4384db2794c5ec9123895218`.
- Telegram remains opt-in/off by default; no production branch, Cron, Quran content, audio, timing, renderer, or approved assets changed. A new manual run is still required; no MP4 has been rendered or visually approved yet.


## 2026-12-22 — Yasser scene-boundary handoff fix
- Run 145 passed dependency setup, Quran reference validation, all regression tests, exact Arabic validation, and KFGQPC archive checksum verification. It failed only at render because the Yasser audio-preparation step did not populate `audio.scene_boundaries_seconds`, which the renderer intentionally requires for sample-timed verse scene cuts.
- Fixed `src/prepare_yasser_manifest_audio.py` to emit cumulative verse cut points from the same ordered source intervals used by the FFmpeg concat graph; set inter-verse silence to zero because the clips are concatenated directly with no inserted silence. Added regression coverage for cumulative boundaries and invalid intervals.
- Commits: `99dd76300f53434034286bf58c807ba5c6ab8497` (prep), `a2b4d41c1da76acfb9b566655ccbf2702d36172e` (tests).
- Await a fresh workflow run. No MP4 has yet passed rendering/technical verification; Telegram remains off; production branch and Cron untouched.
