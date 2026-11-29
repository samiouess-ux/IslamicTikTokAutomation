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

## Preview review — 2026-11-29 (REJECTED / INVALID)

- Preview run `46319166579` completed technically, but it is NOT an approved visual result and must not be described as a successful representative preview.
- The rendered file was only 9.51 seconds and used a two-ayah test passage (Ash-Sharh 94:5–6). It is not a full-length or representative production-equivalent video.
- Visual inspection found the unwanted dark translucent panel/frame still behind the Quran/title text, contrary to the user's previously stated design requirement. The sampled frames also showed repeated waterfall/forest imagery across most of the clip, with insufficient visible scene variety.
- The workflow log's four balanced intervals and photo/video alternation do not prove the rendered visual output is correct. The preview is rejected; do not merge or activate this branch based on this artifact.
- The preview does not authorize changing the production renderer, text layout, overlays, Quran content, translation, audio, ayah timing, Zoom, Telegram, Cron, or publishing. Preserve the exact approved text presentation and keep the background-scene work isolated.
- Next review must use a genuine full-length representative manifest and inspect frames distributed across the entire output. Verify distinct scene identities and actual photo/video rendering in the resulting frames, not only workflow logs. Do not claim success until visual evidence supports it.
- Production branch `feature/telegram-review-notifications` remains untouched; no merge or activation is authorized.
