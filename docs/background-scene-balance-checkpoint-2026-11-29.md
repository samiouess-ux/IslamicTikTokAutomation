## Background-scene balance checkpoint — 2026-11-29

- User approved a narrowly scoped visual change on a separate branch: 4–5 background scenes per video, distributed evenly over the full video duration, with a mix of approved still photos and moving videos, and scene choices related to the surah/ayah meaning where the approved library supports a reasonable match.
- Preserve the existing gentle photo Zoom exactly as implemented. Do not alter audio, Quran text, translation, timing/synchronization, title/ayah design, overlays, Telegram delivery, Cron/schedule, publishing, or any other renderer behavior.
- Source production branch at checkpoint: `feature/telegram-review-notifications`, HEAD `38548a3dea767ffcad4f4331b372c849f1fed1b5`. `main` remains untouched.
- Work is isolated on `feature/background-scene-balance`, created from the production branch head. No changes have been made to the production branch.
- Initial code inspection found the mixed photo/video renderer currently receives one scene per ayah, so it changes backgrounds too frequently. It already contains the requested gentle photo Zoom expression; that expression must remain unchanged.
- Implementation plan: group consecutive ayah scenes into 4–5 duration-balanced background segments; select approved assets with a deterministic semantic-tag preference and media-type variety; preserve photo/video-specific rendering and existing transitions; keep per-ayah Quran overlays/audio boundaries untouched. Add regression tests for balanced grouping, 4–5 scene cap, semantic preference, media variety, and Zoom preservation.
- No production render, Telegram send, Cron run, TikTok publishing, credentials, or schedule changes are authorized by this checkpoint.
- Status: checkpoint saved; implementation and tests in progress.

## Implementation progress

- Added duration-balanced grouping of consecutive ayah scenes into 4–5 background intervals in `src/background_mixed_renderer.py`.
- Added conservative Arabic/English keyword associations against the existing approved asset categories/tags. When a matching approved asset exists, it is preferred; otherwise the deterministic approved rotation remains the fallback.
- Kept media-specific photo/video preparation and alternating media-type preference. Existing photo Zoom expression remains exactly `z='min(1+0.00012*on,1.035)'`.
- Integrated grouping only into the optional mixed photo/video background path in `src/render_video_scenes.py`. The per-ayah overlay loop and audio timing construction were not changed.
- Added regression tests for five balanced intervals, four intervals, semantic matching, invalid timing, existing photo/video rendering, and media-type alternation.
- Added an isolated GitHub Actions workflow that checks out only `feature/background-scene-balance`, compiles the changed modules, runs the focused tests, and asserts the Zoom expression is unchanged.
- First CI run `46318262992` exposed a final-group coverage bug in the new grouping function. The test caught it; fixed by ensuring the last group consumes all remaining ayah scenes.
- Second CI run `46318318957` passed against code commit `5a104d789f103609f47553ccab22371c5a1c98dc`: module compilation succeeded, all 7 focused mixed-background tests passed, and the workflow verified the exact Zoom expression is unchanged and the checked-out branch is the isolated feature branch.
- Production branch remains untouched. No render, Telegram, Cron, or TikTok action has been run.

## Preview review and correction — 2026-11-29

- Preview run `46319166579` was rejected: it rendered only 9.51 seconds from the two-ayah smoke-test manifest, retained the unwanted dark translucent text panel, and showed repeated waterfall/forest imagery. It is not an approved visual result.
- Source inspection confirmed production had both a subtle full-frame tint and an unwanted rounded dark panel behind the Quran text. The first attempted correction mistakenly removed both. Corrected the isolated feature branch: restored the exact original subtle full-frame tint `(18, 42, 34, 30)` for text contrast, while keeping the rounded panel removed. No title ornament, Arabic/English text positions, verse-number treatment, font sizes, audio, per-ayah timing, or photo Zoom changes were made in this correction.
- Updated the regression test to require the subtle full-frame tint and reject the rounded panel. Earlier test run `46320100716` passed before this correction; a new verification run is required for the corrected source.
- The first representative-length attempt, run `46320104053`, failed safely because the actual processed audio was 62.575 seconds (not the manifest's stated ~43 seconds), exceeding the renderer's 60-second limit. No audio was trimmed or time-stretched.
- The preview workflow now creates a review-only five-ayah slice (Ash-Sharh 94:1–5) from the existing review-only source manifest and verified official archive. This is for visual review only; the 94:1–5 recording is not production-approved and must not be published or treated as approved recitation. Its audio duration is derived from the processed source clips; no time-stretching is performed. The workflow is set to validate the rendered duration before artifact upload.
- New representative preview run `46320242500` produced a 39.26-second review-only clip with five logged background intervals, alternating photo/video/photo/video/photo. Its visual inspection is still pending. The clip predates the tint restoration and is therefore not a valid final preview. A new run and visual inspection are required. Do not approve until the MP4 is successfully rendered, its exact duration is verified, and sampled frames across the entire timeline are inspected for: no rounded panel, original subtle full-frame tint retained, 4–5 distinct backgrounds distributed evenly, photo/video variation where available, coherent transitions, and unchanged per-ayah text/audio timing.
- The isolated branch remains `feature/background-scene-balance`; production branch `feature/telegram-review-notifications` remains untouched. No merge, Telegram send, Cron execution, or TikTok publishing is authorized.
