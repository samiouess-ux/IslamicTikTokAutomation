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
- Second CI run `46318318957` is running against commit `5a104d789f103609f47553ccab22371c5a1c98dc`; final result pending at this checkpoint.
- Production branch remains untouched. No render, Telegram, Cron, or TikTok action has been run.
