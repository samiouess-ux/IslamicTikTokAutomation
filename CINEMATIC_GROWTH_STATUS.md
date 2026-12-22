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
