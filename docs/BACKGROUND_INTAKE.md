# Background library intake and rotation

## Moving-video background intake

Use `.github/workflows/review-background-candidates.yml` for every new video-background batch.

1. Add candidate metadata to `data/background_candidates.json`. New candidates must start with `approved=false`, `user_approved=false`, and `download_verified=false`.
2. Push the catalog change to the working branch. The preview workflow runs automatically. For a smaller review, dispatch the workflow with newline-separated candidate IDs.
3. The workflow downloads each selected clip, verifies it with FFprobe, records the actual dimensions and duration in its report, creates a vertical 9:16 center-crop contact sheet, and composites the existing approved Quran layout over the candidate crops.
4. Review the contact sheets and source pages. A successful download/probe is not visual approval.
5. Only after the user explicitly approves a candidate may its three activation flags be changed to `true`. Keep the actual FFprobe dimensions and duration, then run the background regression tests.

The workflow is deliberately read-only: it has `contents: read`, uploads only the review report/contact sheets, and never updates the catalog, activates a candidate, sends Telegram, changes Cron, or publishes to TikTok.

## Photo backgrounds

Photo assets remain governed by `data/background_photos_manifest.json` and its explicit `approved_photo_ids` allowlist. Keep the existing photo download/validation and review process; never add a photo to the allowlist merely because a file exists.

## Daily rotation

The live daily path is `.github/workflows/build-quran-audio-inventory.yml` → `src/render_quran_review_previews.py` → `src/quran_visual_history.py`.

- The renderer loads the persistent visual history before choosing scenes.
- Selection avoids IDs and visual categories from the previous six confirmed Telegram deliveries, and avoids reusing an asset within the current video until the pool is exhausted.
- History is recorded and pushed only after Telegram confirms delivery. The existing pending-delivery guard protects an unresolved send from silently losing its history.
- The current catalog contains 17 approved moving-video records and 41 approved photo IDs. The live renderer's loaders make 58 assets available when all approved local photo files pass validation.
- Audit of the six most recent recorded deliveries found 37 distinct background IDs and no repeats.

Do not add another scheduler, agent, or history store. Cron remains only the external trigger; the existing daily workflow owns rendering and visual-history persistence. Preserve the current rotation behavior unless a test or delivery record proves a specific defect.
