## Reference-renderer verification checkpoint — 2026-11-20

- Active branch HEAD for the renderer change: `1fc2653e959127dcb662fe5da21800a52f761bd3`; `main` was not touched.
- Latest change mirrors the original left title ornament pixels horizontally to form the right ornament, avoiding the previous right-side color-key contamination from the reference sunset background.
- Quran batch engine tests run `44767324280` completed successfully; its artifact `quran-reference-layout-preview` (artifact ID `14646337091`) was downloaded and visually inspected. Isolated request pipeline run `44767324293` passed. Background review run `44767324368` passed.
- The new preview shows both title ornaments complete and symmetrical, the original floral divider, dynamic gold ayah medallion, white Arabic, and English Saheeh International translation. The artifact uses a neutral dark test background; it is not a final moving-background MP4 and does not prove pixel-identical typography for every surah. Human approval of the exact reference match remains pending.
- Full inventory workflow run `44767324340` stopped safely before rendering: the first candidate, Al-Kahf 18:19, measured `66.116` seconds as one complete ayah, exceeding the hard 60-second single-ayah ceiling. Rendering, Telegram delivery, history update, and TikTok publishing were skipped. No Quran text/audio was cut or sped up.
- No Cron execution, production Telegram send, TikTok publishing, schedule/credential change, or modification to `main` occurred.
- Next: inspect the candidate-selection handling for a whole ayah that exceeds 60 seconds so one exceptional ayah cannot block the entire daily candidate, while preserving the complete-ayah rule, 60-second ceiling, no-repeat history, and explicit deferred tracking. Do not relax the duration guard or trigger production delivery. Keep visual approval pending until the user confirms the preview matches the reference.
 
## Reference-renderer follow-up — 2026-11-20

- Refined the reference ornament extraction to reject smooth background glow using local edge detail plus gold-color masking.
- Cleared only the central digit area of the reference ayah medallion before drawing the dynamic Arabic-Indic ayah number.
- Adjusted Arabic title/ayah font sizing and increased spacing from the medallion; narrowed the English translation line width to reduce crowding.
- Render-only validation run `44738115227` completed successfully, including module compilation, Quran catalog/batch/visual tests, sample still rendering, artifact upload, orchestrator test, and test-only safety check. Its artifact was `quran-reference-layout-preview`.
- A subsequent renderer refinement is on branch head `0741c38ea1231b92ec93b857cc17b573185b3a52`; a fresh CI run for that exact head has not yet been confirmed. The sample artifact from the earlier successful run is not proof that this latest refinement is visually correct.
- No Telegram delivery, Cron execution, TikTok publishing, or production scheduling was performed. `main` remains untouched.
- Next: run/verify tests against the latest branch head and inspect the resulting sample against `references/approved_quran_design.png` before calling the design approved.

## Approved reference renderer — visual sample and validation update (2026-11-20)

- Source image: `references/approved_quran_design.png`; original PNG remains unchanged.
- Renderer now extracts the reference's title brackets, floral divider, and ornate ayah medallion directly from the image using a gold/detail mask. The former hand-drawn bracket/divider implementation has been removed.
- The Arabic text zone is centered below the divider, the verse marker is placed at the reference's left position, and the English translation is constrained to the four-line reference width for the Al-Kahf 18:7 sample. Text fitting still preserves complete Arabic/English content.
- A dedicated test-only workflow step renders still previews and uploads artifact `quran-reference-layout-preview`. Artifact from run `44739340182` (artifact ID `14630530123`) was downloaded and visually inspected. It is a still-layout sample composited over a neutral gradient, not a final moving-background MP4.
- Validation: Quran batch engine tests run `44739340182` passed; isolated Quran request pipeline run `44739340187` passed. The test workflow also verified it does not send Telegram or publish to TikTok. Earlier failures were corrected: the old-font-size assertion and the four-line width expectation were updated to the reference layout.
- The separate full inventory/render workflow run `44739340225` failed before rendering because Friday Al-Kahf ayah 18:19 measured 66.116 seconds, above the existing 60-second single-ayah ceiling. It was correctly deferred; this is an audio-duration/candidate-selection blocker, not a visual renderer failure. No Telegram send occurred.
- Visual review confirms the reference-derived ornament shapes are now used, but this sample is not yet final human approval of every surah title/verse layout. The dynamic title text remains typeset with Amiri Bold; do not claim pixel-identical calligraphy for every surah.
- No Cron, Telegram, or TikTok action was triggered. `main` remains untouched. All work is on `feature/telegram-review-notifications`.
- Next: continue visual refinement against the same reference and separately investigate the existing Friday long-ayah candidate-selection blocker without relaxing the duration guard.

## Approved reference implementation — 2026-11-20

- The user-confirmed source image is stored at `references/approved_quran_design.png` (the original uploaded PNG, unchanged).
- The image was retrieved and visually inspected from the conversation file library. It is the binding visual reference; no substitute ornament or redesigned layout is approved.
- Replaced the hand-drawn title brackets/divider in `src/render_quran_review_previews.py` with gold-pixel extraction from the original reference image. The renderer now fails closed if the reference PNG is missing.
- Replaced the simple circular ayah marker with the ornament pixels extracted from the reference medallion; the ayah number remains dynamic.
- Repositioned the Arabic and English text zones toward the reference composition while preserving full-ayah/full-translation fitting safeguards.
- Updated `tests/test_render_quran_review_previews.py` to assert that both title brackets, divider, and medallion are sourced from the checked-in reference. Added the reference image to the inventory workflow's push path filters.
- Validation: Quran batch engine tests run `44737796585` passed; isolated Quran request pipeline run `44737796430` passed. Full inventory/render/artifact workflow run `44737801914` was still in progress at the last check. A prior run on the renderer-only commit failed because tests still asserted the old hand-drawn ornament pixels; those assertions were updated in the next commit and the two test workflows then passed.
- Human visual inspection of a newly rendered preview is still pending; automated tests do not prove pixel-perfect visual match. Do not call the final video design approved until the actual preview artifact is inspected against the reference.
- No Cron job was triggered or changed. No Telegram send was performed. TikTok publishing remains manual. All changes are confined to `feature/telegram-review-notifications`; `main` is untouched.
- Next action: inspect the new render-only artifact from run `44737801914`, compare it with the reference, and correct any mismatch before approval.

# PROJECT MASTER LOG

## Project identity
- Repository: `samiouess-ux/IslamicTikTokAutomation`
- Authoritative working branch: `feature/telegram-review-notifications`
- Never modify `main`.
- Existing engine must be improved in place; do not rebuild it.
- TikTok publishing remains manual after the user's review.
- Daily delivery continues through the existing external Cron and original Telegram bot. Do not change Cron, bot, credentials, delivery architecture, or schedule without separate explicit approval.

## How to use this log
This is the ongoing project handoff and decision log. Read it together with [ORCHESTRATOR_BASELINE_2026-11-19.md](ORCHESTRATOR_BASELINE_2026-11-19.md) before resuming work.
After each meaningful phase, update this file with:
1. Date and active branch HEAD.
2. Evidence inspected.
3. Decisions confirmed by the user.
4. Exact files changed (if any).
5. Tests run, their exact results, and workflow links/IDs.
6. Open issues and the single next action.

Never claim a change, test, delivery, or documentation update succeeded unless the GitHub result or workflow evidence was checked. Distinguish code inspection from automated tests and from human visual/audio review.

## Non-negotiable working rules
1. Confirm the active branch and current HEAD before each task.
2. Inspect the relevant source, tests, workflow, and logs before proposing a change.
3. Prove the exact gap before suggesting a fix.
4. No code, workflow, configuration, or production behavior changes without the user's explicit approval.
5. Keep approved changes small, isolated, and reversible; preserve working functionality.
6. Run focused automated tests first, then only necessary regression tests. Do not repeat successful tests without a code/input/environment change or a diagnostic reason.
7. Do not ask the user to perform routine tests. Ask only for genuinely human-only checks, such as reviewing video appearance/audio or providing TikTok Studio metrics.
8. Never send a real Telegram video just to test code. Keep test-only execution isolated from production send and delivery-history writes.
9. Do not alter Cron, Telegram credentials, the original bot, delivery schedule, delivery architecture, or TikTok auto-publishing policy without separate explicit approval.
10. Record outcomes here. If a task is incomplete, say so clearly and leave the next step explicit.

## Confirmed operating requirements
- Three daily Quran videos are prepared and delivered to the original Telegram bot for the user's review.
- The user uploads to TikTok manually; no automatic TikTok publishing.
- Quran content must retain Arabic Quran text and the English Saheeh International translation; do not replace it with French.
- Quran recitation only; no music.
- Preserve whole ayahs; never cut an ayah or speed up recitation to satisfy a duration limit.
- Friday behavior prioritizes Surah Al-Kahf as previously specified.
- Keep variety in visual backgrounds and avoid unnecessary repetition where the finite approved asset library permits.
- User prefers short, clear, step-by-step guidance and does not want repeated low-value manual tests.

## Existing baseline reference
- Baseline document: [docs/ORCHESTRATOR_BASELINE_2026-11-19.md](docs/ORCHESTRATOR_BASELINE_2026-11-19.md)
- Baseline documentation commit: `e26b7048fb6ee3be220f827fa0ef56a31b340180`
- Baseline inspection recorded the successful workflow run `44512334782` (#514), including a confirmed Telegram delivery (`message_id=124`) and a 30.725-second 1080x1920 video. These are historical observations, not a claim about current live status.
- The baseline notes the workflow has `push` (path-filtered) and `workflow_dispatch` triggers, while the user-confirmed daily launches are handled externally by Cron.
- The baseline also records the current source duration limit of 45 seconds and a mismatch with earlier user-approved 40-second guidance. Do not silently change the limit.

## Work log

### 2026-11-19 — TikTok Growth read-only audit (in progress)
**Branch / repository state**
- Branch: `feature/telegram-review-notifications`
- Latest observed branch commit before this log was created: `e26b7048fb6ee3be220f827fa0ef56a31b340180`
- The branch was confirmed to exist.
- No source code, workflow, schedule, Telegram, or production configuration was changed during this audit.

**Files and paths inspected**
- `src/quran_social_caption.py`
- `tests/test_quran_social_caption.py`
- `.github/workflows/build-quran-audio-inventory.yml`
- `docs/ORCHESTRATOR_BASELINE_2026-11-19.md`
- `src/prepare_quran_review_batch_audio.py` was previously inspected for the duration-limit mismatch.
- The workflow section inspected shows `build_social_caption()` is called immediately before Telegram send and its JSON output is saved under `output/telegram_captions/`.

**Observed current behavior**
- Caption generation produces Arabic and English text, with a limited theme selection based on words in the English translation.
- Exactly five hashtags are currently generated.
- Hashtag selection is deterministic from the video/candidate ID; this is not a persistent global history of previously used captions, hooks, CTAs, and hashtags.
- No dedicated opening-hook generator or varied CTA system was found in the inspected caption builder and workflow paths.
- No TikTok performance analytics/feedback loop was found in the inspected paths. This is a scoped finding, not proof that no related functionality exists anywhere in the repository.
- The Quran delivery history tracks used ayah references; it is not a social-caption/hashtag history and should not be repurposed without design review.
- Static review identified a likely Arabic hashtag classification bug in the Unicode range test in `src/quran_social_caption.py`. The existing tests do not appear to assert the actual Arabic-vs-English classification. This finding still needs a focused regression test against the current branch before any fix is proposed as fully confirmed.

**User-requested direction — proposed, not yet implemented**
- Increase the hashtag count above five; proposed initial target is 8–10 per post, subject to quality and tests.
- Every post should contain both Arabic and English hashtags.
- Mix broad relevant tags with tags genuinely related to the selected ayahs; avoid filler and irrelevant trending tags.
- Improve and vary bilingual captions.
- Add respectful, Quran-appropriate hooks and natural varied CTAs.
- Consider persistent rotation/history for captions, hooks, hashtags, and CTAs, avoiding duplicate systems and preserving history safely.
- Do not invent tafsir, religious claims, or unsupported meanings from keyword matching.
- Do not change Telegram delivery or enable TikTok auto-publishing.

**Approval boundary**
- The user approved creating this project log and recording the current findings.
- The user has NOT yet approved any source-code or workflow changes.
- The user has NOT yet approved a final hashtag count or implementation design.
- The audit is still read-only; no code fix or new social history file has been created.

**Next action**
1. Continue read-only inspection of all relevant caption/hashtag/history call sites and test coverage on this branch.
2. Run or otherwise establish a focused, non-production regression check for the Arabic hashtag classification defect; do not dispatch the production workflow or send Telegram.
3. Present a concise evidence-based implementation proposal (exact files, data-history strategy, migration/compatibility risks, and focused tests).
4. Wait for explicit user approval before changing code.

## Current status
- Project log: created and verified in this commit.
- TikTok Growth audit: in progress, read-only.
- Source changes: none in this phase.
- Production schedule / Telegram / publishing behavior: unchanged.


### 2026-11-19 — TikTok Growth audit: workflow and safety-path inspection
**Branch / repository state**
- Branch: `feature/telegram-review-notifications`
- Latest observed branch HEAD before this documentation update: `2a77d4d9c9d33b182f0f276a4ec6dc4a670db905` (the master-log creation commit).
- Branch existence was rechecked. The recent-commit listing identifies the same commit as the latest observed branch commit at inspection time.
- No source, test, workflow, Cron, Telegram, credential, or production configuration files were changed.

**Additional files and paths inspected**
- `src/record_quran_delivery.py`
- `src/quran_delivery_attempt.py`
- `src/send_telegram.py`
- `tests/test_send_telegram.py`
- `tests/test_telegram_workflow_safety.py`
- Relevant workflow sections covering candidate generation, caption creation, Telegram reservation, send, and confirmed-delivery finalization.

**Confirmed integration and safety observations**
- The active workflow creates each caption JSON by calling `build_social_caption(manifest, candidate_id)` immediately before calling `src/send_telegram.py`.
- `send_telegram.py` composes Arabic caption + Arabic hashtags + English caption + English hashtags, then appends the manual-review notice. It enforces Telegram's 1,024-character caption limit.
- The workflow reserves Quran delivery before Telegram send and records ayah history only after the send step succeeds. Existing safety tests assert this ordering and the test-only skip conditions.
- `data/quran_delivery_history.json` is specifically an ayah-reference/delivery ledger. It is not a safe substitute for a social-content repetition ledger.
- The workflow's test-only render path is designed not to send Telegram and not to reserve/finalize production ayah history. No workflow was dispatched during this audit.
- No separate caption/hashtag history file or social-performance feedback integration was established by the files inspected so far. This remains a scoped audit result, not a claim that every repository path has been exhaustively enumerated.

**Focused Unicode reproduction**
- Reproduced the exact current predicate from `src/quran_social_caption.py` against `#القرآن_الكريم` and `#Quran`.
- Current predicate result: Arabic field = empty; English field incorrectly contains both tags.
- Correct Unicode range predicate result: Arabic field contains `#القرآن_الكريم`; English field contains `#Quran`.
- This was an isolated Python reproduction of the fetched source expression, NOT execution of the repository's unittest suite and NOT a committed regression test.
- Existing `tests/test_quran_social_caption.py` does not currently assert Arabic/English classification directly.

**Current audit conclusion**
- The Unicode classification defect is now demonstrated with a minimal reproduction and is ready for a small regression test/fix proposal.
- The Telegram integration point is localized to caption generation before send; the sender already accepts the bilingual field structure.
- Any persistent social-content history should be a separate store/module, with an explicit rule for when an item is marked used. It must not mutate the Quran ayah ledger and must not interfere with Telegram's pending reservation/finalization protocol.
- Caption/hashtag growth must also account for the sender's 1,024-character Telegram caption cap; a larger hashtag count cannot be added blindly.
- No final hashtag count or persistent-history schema has been approved by the user.

**Next action**
1. Finish checking any remaining repository-wide social-history/caption call sites where accessible on this branch.
2. Present the minimal Unicode fix and a safe, separately scoped design for bilingual captions, hooks, CTAs, hashtag count/quality, and anti-repetition.
3. Wait for explicit approval before changing source code or workflow.


### 2026-11-19 — TikTok Growth phase 1: Arabic hashtag classification fix
**Branch / commit**
- Working branch: `feature/telegram-review-notifications` only.
- Starting HEAD verified before this change: `b783b3e188a60ad336b1be7b2e24cc4489f44d8a`.
- Change is limited to the caption classifier, its focused regression test, and this log.

**Change**
- Replaced the incorrectly escaped Unicode-string comparison with a numeric Arabic Unicode-block check (`0x0600 <= ord(ch) <= 0x06FF`).
- Added a regression test proving Arabic tags are classified as Arabic and English tags contain no Arabic-block characters.
- Hashtag count, caption wording, rotation, Telegram composition, workflow behavior, Cron, credentials, and delivery history are unchanged.

**Validation status**
- The regression test has been added but has not yet been run in the repository environment.
- No production workflow was manually dispatched and no Telegram video was sent by this change.
- Awaiting the push-triggered inventory workflow result; its push trigger is limited to the existing branch and this workflow's configured path filter.

**Next action**
- Inspect the resulting workflow run and its caption test result. If successful, close this phase; otherwise diagnose only the failing test without expanding scope.


### 2026-11-19 — TikTok Growth phase 1: isolated validation result
**Branch / commit**
- Branch HEAD confirmed before this documentation update: `e5257ba4ae4990bcc8c391ba00088c6cad5dca17`.
- No source, test, workflow, Cron, Telegram, credential, or production behavior was changed during this validation step.

**Validation**
- The push-triggered GitHub Actions run #516 (`44577566460`) completed with conclusion `success`: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/44577566460
- This workflow did NOT execute `tests/test_quran_social_caption.py`; the caption test is not listed among its job steps. Therefore its green conclusion is not evidence that the new caption regression test passed.
- Ran a local isolated Python check using the exact corrected Unicode predicate and the same representative Arabic/English tags. Result: PASS — Arabic tags were classified as Arabic, English tags as English, and the five-tag total was preserved.
- Limitation: this was a focused predicate-level check, not execution of the repository's full unittest file. The committed regression test remains unverified in the repository test environment.
- No Telegram send, production workflow dispatch, Cron test, or delivery-history write occurred.

**Outcome / next action**
- The Unicode fix is committed and the focused predicate behavior passed an isolated check.
- Phase 1 is not marked fully test-complete until `tests/test_quran_social_caption.py` is executed as a repository test.
- Next action: obtain a safe way to run that exact test file without invoking the production video/Telegram workflow; then record its exact result. Do not ask the user to use external Cron for testing.


### 2026-11-19 — TikTok Growth phase 1: caption unit test execution
**Branch / source**
- Tested the exact contents fetched from `feature/telegram-review-notifications` at the time of validation.
- Source blob: `e1f0ea30d4e4d293b90ce5c5fcf11af534bdffe6`.
- Test blob: `fd0a163d9b4717a239ed7054d1e19617367053bc`.

**Test result**
- Executed `python -m unittest discover -s tests -v` in an isolated temporary Python directory populated with those fetched source and test file contents.
- Result: **PASS — 4 tests, 0 failures, 0 errors**:
  - exactly five hashtags and thematic caption
  - rotation between video IDs
  - general fallback for unknown topic
  - Arabic/English hashtag classification regression
- This verifies the fetched module and test file together. It was not a checkout of the full repository, and it does not replace the separate GitHub Actions workflow result.

**Safety**
- No source or test files were changed in this validation step.
- No Cron test, production workflow dispatch, Telegram send, credential change, or delivery-history write occurred.

**Outcome**
- The targeted `test_quran_social_caption.py` suite is now verified: 4/4 passing.
- TikTok Growth phase 1 (Arabic hashtag language classification fix) is test-complete. Any next growth improvements remain a separate phase and require the user's approval.


### 2026-11-19 — TikTok Growth phase 2: read-only implementation audit
**Branch**
- Active branch verified: `feature/telegram-review-notifications`.
- HEAD before this audit record: `0266fc86f440e3d2fb9fa59e23db235b70d16e78`.
- Audit only; no source, workflow, Cron, Telegram, credential, or delivery-history changes.

**Verified current behavior**
- `src/quran_social_caption.py` is the active caption builder invoked in the Telegram-send step of `.github/workflows/build-quran-audio-inventory.yml`.
- It builds Arabic and English captions, chooses one of a small set of themes by keyword counts in the English translation, and returns exactly five deterministic hashtags.
- The caption wording currently has only fixed generic endings ("استمع وتدبّر" / "Listen and reflect"); no dedicated opening-hook selection or CTA rotation was found in this builder.
- The workflow's regression-test step runs `test_quran_social_caption.py` and `test_send_telegram.py`.
- `src/send_telegram.py` composes the Arabic caption, Arabic tags, English caption, English tags, and manual-review notice; it rejects a caption longer than 1,024 characters before sending.
- The existing caption tests explicitly enforce exactly five unique hashtags. Any count increase therefore requires updating that contract and its tests.
- `src/hashtag_strategy.py` is present and defines a separate multilingual deterministic hashtag strategy, including French, Turkish, and Indonesian fields. The active inventory workflow does not call it in the inspected send path, and no corresponding test file appears in the repository tree. It must not be integrated blindly: the current project requirement is Arabic + English, not additional languages.
- `data/quran_delivery_history.json` is the Quran ayah reuse ledger. It is not an appropriate store for social caption/tag repetition history.

**Gaps and risks**
- No persistent global history for used captions, hooks, CTAs, or hashtag combinations was identified in the inspected active path.
- Theme matching is a lightweight English-keyword heuristic, not tafsir. New copy must avoid presenting inferred meanings as authoritative religious interpretation.
- More hashtags and bilingual copy must remain within Telegram's 1,024-character caption limit.
- A social-history store must be separate from the ayah ledger and must not mark content as delivered on test-only, failed, or ambiguous Telegram outcomes. The safe integration point needs an explicit idempotent design around confirmed Telegram delivery.

**Smallest proposed implementation plan — not yet approved**
1. Extend the active caption builder with a curated bilingual opening-hook library and respectful Arabic/English CTA variants, without changing Quran text or claiming tafsir.
2. Increase the hashtag set from five to a user-approved count above five; keep tags relevant and Arabic/English only. Validate the complete composed Telegram caption against 1,024 characters.
3. Add a dedicated social-content history file/module, separate from Quran ayah history, with deterministic candidate selection and duplicate avoidance. Record use only after confirmed Telegram delivery, with safe retry/idempotency handling.
4. Add focused unit tests and a test-only validation path that never sends Telegram or mutates production delivery history.

**Decision**
- This is a read-only audit and proposal only. No implementation has started.
- Wait for the user's explicit approval of the scope and hashtag target before changing code.


### 2026-11-19 — TikTok Growth phase 2: bilingual copy and hashtag rotation implemented
**Approval and confirmed requirements**
- The user approved implementation after the read-only audit.
- Corrected hashtag requirement: **exactly five hashtags per TikTok post**, not more than five.
- Use Arabic and English only; current implementation emits three Arabic and two English tags per post.
- The user clarified that the desired variety comes from a broad rotating library across posts, not a larger number of hashtags on one post.

**Implementation**
- Expanded the active hashtag pools to 20 Arabic and 20 English relevant tags. Two generic Arabic tags, one generic English tag, and the theme-matched Arabic/English pair make exactly five.
- Added ten curated bilingual opening hooks and ten bilingual CTA variants. Copy is selected with deterministic tie-breaking and least-used-first counts.
- Added a separate persistent social-content history. It tracks confirmed post hashtag use, hook IDs, and CTA IDs; it is not mixed with Quran ayah delivery history.
- The workflow reads this social history when preparing the caption and records the selected social content only after the Telegram sender step reports success. Test-only runs and push-triggered builds skip recording. Recording is idempotent for a repeated candidate ID and rejects conflicting content.
- Existing Telegram sender remains unchanged and continues to reject a complete caption longer than 1,024 characters.
- TikTok publishing remains manual. No Cron, Telegram credentials, bot, daily schedule, Quran text, translation, recitation, or Quran ayah history behavior was intentionally changed.

**Exact files changed**
1. `src/quran_social_caption.py`
2. `src/quran_social_history.py` (new)
3. `tests/test_quran_social_caption.py`
4. `tests/test_telegram_workflow_safety.py`
5. `.github/workflows/build-quran-audio-inventory.yml`

**Validation**
- First push run #521 (`44601646099`) exposed one outdated assertion that expected the old fixed hashtag to appear in every generated post. The implementation's new rotation correctly selected a different Arabic tag; the test was corrected to assert language classification and pool membership rather than a fixed per-post tag.
- Final push run #522: **PASS**, run ID `44601960747`, commit `c19b9f3d76ccebfc47e9be20a2c28d7aa8d60383`.
  - Link: https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/44601960747
  - Caption/rotation tests: 7 passed.
  - Telegram sender tests: 8 passed.
  - Telegram workflow safety tests: 9 passed.
  - The complete workflow completed successfully.
  - Because this was a `push` event, the Telegram reservation, Telegram send, confirmed-delivery history write, and history-sync steps were all skipped. No real Telegram video was sent.
- Branch HEAD verified after the implementation: `c19b9f3d76ccebfc47e9be20a2c28d7aa8d60383`.

**Open review item / next action**
- Code and automated validation are complete. The first actual scheduled delivery using this version will create the initial `data/quran_social_history.json` entry only after Telegram confirms delivery. The user can then review the caption variety on a normal delivered video; no separate test delivery is needed.
- Do not claim the new copy's TikTok performance is proven until actual post metrics are reviewed.


### 2026-11-19 — First Telegram caption sample reviewed after copy-rotation update
- The user shared the Telegram caption received for Surah Al-Humazah, verses 1–8.
- Observed output contains an Arabic caption and an English caption.
- Hashtag count and language split are exactly as required: **3 Arabic + 2 English = 5 total per video**. The user explicitly confirmed this is the intended per-video format.
- This sample is a successful format/count check. It does not by itself prove cross-video rotation or absence of repetition; compare subsequent delivered captions against the persistent social-content history.
- No code, hashtag pools, caption rules, scheduler, Telegram bot/settings, or delivery history were changed for this review.

### 2026-11-19 — TikTok Growth roadmap order confirmed by user
**Authoritative order — preserve this sequence; do not ask the user to repeat it**
1. **Completed; do not redo without evidence of a defect:** bilingual captions and hooks/CTAs, exactly five hashtags per post (3 Arabic + 2 English), expanded rotating hashtag pools, persistent social-content rotation/history, and the associated tests from Growth phases 1–2. Phase 1 Arabic hashtag classification fix and Phase 2 copy/hashtag rotation are recorded above; final validation was GitHub Actions run #522 (`44601960747`), with 7 caption/rotation, 8 Telegram sender, and 9 workflow-safety tests passing.
2. **Next priority — video-level growth/retention improvements:** inspect the existing video opening and first two seconds, then identify concrete improvements to the visual hook, pacing, and viewer retention. Audit the current renderer and design before changing anything; preserve Quran accuracy, approved visual rules, recitation-only audio, and manual Telegram review.
3. **Following priority — visual variety and anti-repetition:** inspect scene/background/layout/transition rotation and its persistent history; improve only the gaps actually found. Do not reintroduce unapproved backgrounds or claim full variety without evidence.
4. **Later, not now — TikTok analytics:** defer performance tracking/analytics until the preceding video-level and visual-variety work has been reviewed and completed. Do not jump to analytics as the next phase.

**Permanent execution constraints**
- Continue only in samiouess-ux/IslamicTikTokAutomation on feature/telegram-review-notifications; never modify main.
- Do not redo completed caption/hashtag work unless a specific regression is demonstrated.
- Do not change the user's working external Cron schedule (04:10, 12:10, 18:10 Africa/Tunis), Telegram bot/settings, or manual-only TikTok publishing.
- Before each implementation phase, inspect current code and logs, state the exact verified gap, make the smallest scoped change, run only relevant safe tests, and record the evidence here and in PROJECT_STATUS.md.
- No production test sends or schedule changes merely to validate growth work.

**Status at this checkpoint**
- This entry records the agreed roadmap and order only. No source code, workflow, Cron, Telegram, or production configuration was changed by this documentation update.
- Next action: read-only audit of the video opening/first-two-second experience and current renderer path; report the specific gap before implementation. Do not revisit completed caption/hashtag phases.

## TikTok Growth phase 2 — opening hook / retention implementation (2026-11-19)
- Active branch: `feature/telegram-review-notifications`; implementation commits: `e1510679bd6c1bc8a4e4107e8f2b2cd3a33dafda` (renderer) and `029a5ed55ac3f2147f4977b7c3714caf40d2763e` (regression test).
- Read-only audit evidence: `src/render_quran_review_previews.py` showed a 0.6-second opaque cover with a hard cut; the first ayah overlay was disabled until 0.6 seconds. `tests/test_render_quran_review_previews.py` explicitly asserted this no-fade behavior.
- Scoped change: the first ayah is now composited from t=0 beneath the opening cover; the cover fades out from 0.4s to 1.2s (0.8-second alpha fade), revealing the first ayah and live background smoothly. The original recitation still starts at t=0 and is not modified. Cover artwork, Quran text, translation, recitation, duration limits, background selection, Telegram, Cron, and TikTok publishing settings are unchanged.
- Updated the focused renderer regression test to assert the overlay order, exact fade timings, first-ayah visibility from t=0, and audio start at t=0.
- Validation status at documentation time: GitHub commit status returned no checks yet; tests and workflow render are **pending**. Do not call this verified until the relevant workflow completes successfully. The push-triggered workflow's Telegram reserve/send/history steps are guarded to run only for schedule or qualifying workflow_dispatch events; this change did not dispatch a send or alter Cron.
- Next action: inspect the CI result for commit `029a5ed55ac3f2147f4977b7c3714caf40d2763e`; if green, inspect the generated review-only preview before considering the retention step complete.


### 2026-11-19 — TikTok Growth phase 2: opening transition verified by Cron delivery and user review
- Active branch: `feature/telegram-review-notifications`; branch HEAD before this documentation update: `57aa4f178e629e4d60281ee0d5be272d68f7b658`.
- Renderer implementation: `e1510679bd6c1bc8a4e4107e8f2b2cd3a33dafda`; regression-test correction: `0a0fe1c0337a67febf0985c64bd12b316db63667` (uses approximate float comparison for the computed 0.4s fade start).
- Automated validation: all three push-triggered workflows for commit `0a0fe1c0337a67febf0985c64bd12b316db63667` completed successfully: Quran batch engine tests (`44612696387`), Quran-wide inventory (`44612696062`), and isolated request pipeline (`44612696031`). The request-pipeline and batch tests were green; inventory/catalog regression and review rendering stages were green.
- Real Cron-triggered workflow run #527 (`44613610568`) completed with conclusion `success` on the same implementation commit. The workflow successfully prepared a distinct-surah candidate, rendered the 9:16 review video, prepared and composited the staged background previews, reserved Telegram delivery, sent one review-only video to the existing Telegram bot, recorded Telegram-confirmed delivery history, and synced that history to the active branch.
- Telegram send and confirmed-history steps both completed successfully. GitHub Actions created the history commits `06df2c2c767add0ab811222a2f09b00a3ea84e9c` (reservation) and `57aa4f178e629e4d60281ee0d5be272d68f7b658` (confirmed delivery/history sync).
- Human review: the user confirmed the delivered video was “باهي برشا” (very good). This is the first actual user visual approval of the new opening transition. The first ayah appearing from t=0 beneath the cover and the 0.4–1.2s fade implementation are now accepted for this phase.
- Scope preserved: no changes to Cron schedule, Telegram bot/credentials, TikTok auto-publishing, Quran text/translation, recitation, or `main`. TikTok posting remains manual.
- Outcome: TikTok Growth phase 2 (opening hook / retention implementation) is complete and validated by automated tests, a successful Cron-triggered Telegram delivery, and user review.
- Next phase, per the user's approved roadmap: read-only audit of visual variety and anti-repetition (backgrounds/scenes/layout/transitions). Do not revisit captions/hashtags or alter production behavior until a concrete gap is verified and scoped.


### 2026-11-19 — TikTok Growth phase 3: read-only visual variety and anti-repetition audit
- Active branch: `feature/telegram-review-notifications`; HEAD before this documentation update: `a2b1648e9b3f79637c9910c9f0c85e4314752a3c`.
- Audit was read-only. No renderer, workflow, background catalog, photo asset, Cron, Telegram, or production setting was changed.
- Active production path confirmed: `.github/workflows/build-quran-audio-inventory.yml` invokes `src/render_quran_review_previews.py` and passes `GITHUB_RUN_NUMBER` as `--background-rotation-index`. The separate `src/render_video_scenes.py` is not invoked by this active scheduled render step; its photo-scene xfade implementation must not be mistaken for a transition already used by the active production renderer.
- Active renderer loads approved moving-video candidates from `data/background_candidates.json` and downloaded stills from `data/background_photos_manifest.json`. The latest successful Cron-triggered run #527 (`44613610568`) recorded 15 eligible moving-video backgrounds + 35 valid photo backgrounds = 50 combined assets. The 35 photo files were present and passed the renderer's image verification in that run.
- Actual run #527 preview report recorded a mountain-sunset photo (`pexels-33406291`) followed by an approved moving mosque-waterfront clip (`pexels-mosque-waterfront-12536108`). The user separately confirmed the delivered video was very good. This proves mixed-media selection worked for that one video; it does not establish cross-video anti-repeat performance.
- Existing protections: per-video selection tracks `used_background_ids` and avoids reusing the same asset until the eligible pool is exhausted; background start selection is deterministic from the run number; four opening-cover templates rotate using the same run-number index.
- Verified gaps:
  1. No persistent background/cover usage history exists alongside `data/quran_delivery_history.json` and `data/quran_social_history.json`. Cross-video avoidance relies on the workflow run number, not confirmed delivery history. Any unrelated workflow run can advance that index; it does not express a true “recently delivered visual assets” window.
  2. The active renderer joins the per-ayah MP4 segments using FFmpeg concat with stream copy. It does not apply a dedicated crossfade/transition at verse-scene boundaries. The 0.8-second alpha fade applies only to the opening cover, not to later scene changes.
  3. The active background order is driven by a single run-number index and a fixed interleaving/order of the photo/video pools; there is no persisted category-level balancing (for example, avoiding several visually similar mosque-exterior or sea/water scenes in consecutive posts).
- Existing test coverage verifies deterministic rotation, within-video non-reuse, asset approval gates, and schedule-index arithmetic. It does not test a persistent cross-video history or scene-transition variety in the active renderer.
- Recommended smallest next design (not implemented): add a separate visual-usage ledger, independent of Quran ayah and social-caption histories, recording background IDs/categories and cover template IDs only after Telegram confirms delivery; use a bounded recent window with safe idempotency for retries. Separately introduce a small curated transition policy for verse boundaries, with tests proving duration/audio/ayah timing remain unchanged. Keep the existing 50 verified assets and approval gates; do not activate unapproved candidates or change Cron/Telegram.
- Approval boundary: this phase was read-only. No source-code or production behavior changes have been made. Wait for explicit approval of the implementation scope before editing renderer/history/workflow.


### 2026-11-19 — TikTok Growth phase 3 implementation: visual history and scene transitions
- Implemented on `feature/telegram-review-notifications`; code/test commits: `ff2c14b0a2abd934b2ecba576bc1fd73b7b77840`, `eb654d6fc8a5256bb86ef2318265c5a4e8d5a506`, `d02d247478d6f0a19de0e787940cac4870338c42`, `36c4170879c38f651955fd442fb78315b2db8107`, `d9b4e3b76639677435b16fa7e86c6686659a14ca`.
- Added independent `data/quran_visual_history.json` and `src/quran_visual_history.py`. It stores delivered background IDs/categories and cover template IDs, is idempotent by candidate ID, and refuses to record without an explicit Telegram-confirmed gate. The production workflow calls it only after the Telegram-send step succeeds, then commits/syncs it with the existing delivery/social histories.
- Renderer now reads the last six confirmed visual deliveries for background ID/category avoidance and the last three for cover rotation. It also tries to avoid category repetition between ayah scenes within the current video. Existing approved 50-asset library and approval checks are unchanged.
- Active renderer now applies 0.35-second video-only crossfades between ayah scene segments. It builds a separate crossfaded video stream, concatenates the MP3 streams with stream copy, and muxes them without audio re-encoding. Crossfade overlap is padded/trimmed to preserve the sum of segment durations. Single-scene previews retain the prior simple concat path.
- Workflow passes `data/quran_visual_history.json` to the renderer and records it only after confirmed delivery. The history JSON itself is intentionally excluded from push path filters to prevent a history-only commit from re-triggering the workflow.
- Added unit tests for bounded visual history, Telegram confirmation/idempotency, recent asset/category avoidance, cover/scene rotation, crossfade offsets/duration padding, and audio stream-copy assembly. The FFmpeg concat manifest newline is tested and fixed.
- Automated validation: Quran batch engine tests run #200 (`44618085196`) succeeded; 103 tests and module compilation passed. Isolated Quran request pipeline run #134 (`44618085318`) succeeded. An earlier run #200 predecessor failed only because the new test asserted a literal backslash-n; corrected in commit `d9b4e3b`, after which both suites passed.
- Full inventory/render smoke run #532 (`44618085215`) is still in progress as of this log entry. It was triggered by a push, not schedule/dispatch; the Telegram reservation/send and delivery-history steps are gated off for this event. No Cron, Telegram send, TikTok publishing, schedule, bot, credentials, or production secrets were changed.
- Completion gate: wait for run #532's real renderer step to pass before marking phase 3 validated. User visual review of the next normally scheduled Telegram video remains separate from automated validation.

### 2026-11-20 — Exceptional whole-ayah duration allowance (45s normal / 60s single-ayah exception)
- User approved a 60-second maximum only as an exception for one complete ayah; the ordinary maximum remains 45 seconds. This supersedes the blanket 45-second cap only for a single ayah whose processed duration is greater than 45.0 and no greater than 60.0 seconds.
- Audio partitioning isolates any 45–60 second ayah into its own video part. It is never combined with neighboring ayahs, cut, or speed-adjusted. Multi-ayah videos remain capped at 45 seconds; a single ayah over 60 seconds remains deferred intact.
- Updated audio preparation, active renderer validation, Telegram reservation validation, and regression tests. The low-level renderer probe accepts at most 60 seconds, while render and reservation gates enforce the single-ayah-only exception.
- Cron schedule, Telegram bot/credentials, Telegram send behavior, TikTok publishing, and `main` were not changed. No manual workflow dispatch or production Telegram test was initiated. Push-triggered CI may run on this branch; push-event delivery gates remain in force.
- Validation status: implementation committed; await the resulting GitHub Actions test/render-only workflow conclusions before calling the change verified.

### 2026-11-20 — Duration-policy validation checkpoint
- Latest code commit: `efb6f710e8a6fafd47e82f350f82a180aabfad8b`.
- Quran engine test workflow run #205 (`44688267334`) passed on that commit.
- Isolated request-pipeline test workflow run #139 (`44688267567`) passed on that commit.
- Full inventory/render-only workflow run #537 (`44688267390`) is still in progress at the distinct-surah audio-preparation step. It was triggered by push; Telegram reservation/send/history steps are gated off for push events. No production Telegram delivery or Cron test was initiated by this change.
- Do not mark end-to-end rendering verified until run #537 completes successfully.

### 2026-11-20 — Exceptional 46.733-second Al-Kahf ayah verified end-to-end (review-only)
- Full inventory/render workflow run #537 (`44688267390`) completed with conclusion `success` on code commit `efb6f710e8a6fafd47e82f350f82a180aabfad8b`.
- The Friday candidate was Surah Al-Kahf (18), ayah 17. Original ayah duration: 49.050 seconds; after the existing edge-silence-only processing: 46.733 seconds. The complete ayah was selected alone; next ayah 18 remained unselected for continuation.
- The active renderer produced `quran_s018_017_110_part_001_REVIEW_ONLY.mp4`, duration 46.733 seconds, 1080x1920, preserving the MP3 audio stream. This directly validates the new 45–60-second single-ayah exception against the previously blocked ayah.
- Quran engine test workflow #205 (`44688267334`) and isolated request-pipeline workflow #139 (`44688267567`) both passed on the same code commit.
- This was a push-triggered render-only validation. Telegram reservation, Telegram send, delivery-history recording, and sync were all skipped; no Telegram video was sent and no production Cron was run. The regular 45-second limit for multi-ayah videos and the 60-second absolute cap for one complete ayah remain enforced.


### 2026-11-20 — Surah-title ornament refinement
- Refined the title cartouche on `feature/telegram-review-notifications` using a restrained manuscript-inspired composition: pointed double contour, symmetrical eight-point rosette terminals, and mirrored leaf-like arabesque details.
- Kept the existing title text and placement, gold accent treatment, and the independent divider/diamond ornament beneath the title. This change is isolated to the surah-title decoration; it does not alter Quran text/translation, audio timing, cover fade, ayah layout, verse medallions, backgrounds, transitions, duration limits, Telegram delivery, Cron, or TikTok publishing.
- Added regression checks for the cartouche top and both rosette terminals. Awaiting automated tests and visual preview review before acceptance.


### 2026-11-20 — Run #540 send-gate diagnosis, correction, and safe recovery
**Evidence**
- Run #540 (`44719548618`) completed with failure on the correct branch. Its render and background-preview preparation steps succeeded; the 46.733-second single-ayah Al-Kahf 18:17 preview was prepared.
- The reservation step committed `data/quran_delivery_pending.json`. The Telegram send step then rejected the preview at a stale inline `duration_seconds > 45` check. The log shows this happened before `subprocess.run(... src/send_telegram.py ...)`; therefore the MP4 send was never attempted. The separate failure notification was accepted by Telegram.
- Delivery-history recording and sync were skipped. The failure did not represent a Telegram API rejection.

**Changes on `feature/telegram-review-notifications`**
- `src/quran_delivery_attempt.py`: added `delivery_duration_limit_seconds(selected_verses)`, the shared rule of 60 seconds for one complete selected ayah and 45 seconds for multiple ayahs; reservation validation now calls this helper.
- `.github/workflows/build-quran-audio-inventory.yml`: send guard now matches the preview to exactly one prepared audio-report item, reads its selected ayahs, and calls the same helper. It no longer has a separate hard-coded 45-second limit.
- `tests/test_quran_delivery_attempt.py`: added focused tests for the shared 60/45-second policy and invalid empty selection. Existing integration tests retain the 46.733-second one-ayah acceptance and multi-ayah-over-45 rejection cases.
- `data/quran_delivery_pending.json`: removed the stale pending reservation only after confirming the send subprocess had not run. No delivery history was written; no ayah was marked as delivered.

**Commits**
- Shared policy: `eb78d36b71869acf60c3fb88cd92f66cdf102041`
- Tests: `f5604c1788f3565f34505bef36f0810fb7379b34`
- Workflow send gate: `6dfbc396cd2330b2288e49320ab47917e8cf01c1`
- Pending reservation cleanup: `20c077653b949c535b43996938145bc0b657d0a8`

**Safety and next step**
- No changes to Cron, schedule, bot, credentials, TikTok publishing, or `main`.
- Await the push-triggered test/render-only workflow result. Push-event conditions keep Telegram reservation/send/history disabled.
- Do not rerun Cron or manually dispatch a production Telegram send until CI is green and the user asks to test.


### 2026-11-20 — Approved reference composition implemented
- Applied the user's approved visual reference to `src/render_quran_review_previews.py` on `feature/telegram-review-notifications` only.
- Removed the dark translucent rounded reading panel, its gold outlines, and the overlay tint. The approved moving/photo background is now unobstructed behind the typography.
- Replaced the enclosed pointed cartouche with open, mirrored gold arabesque brackets around the surah title, and retained a separate gold floral divider beneath it. Repositioned the Arabic ayah, left-side gold circular ayah number, and centered English translation to match the approved reference's hierarchy.
- Kept the original Quran Arabic/English content, font family, audio streams, scene/background selection, transition, cover behavior, duration limits, Telegram bot, Cron, and manual TikTok publishing unchanged. Only the active ayah-frame visual overlay was changed.
- Added regression assertions for panel-free transparency and the new ornament/layout. CI validation is pending; do not ask for a production Cron run until green.

- CI follow-up: the initial isolated renderer suite passed all rendering/layout cases except one assertion that sampled a pixel beside (rather than on) the new bracket stroke. Corrected the test sample to the stroke coordinate `(178, 438)` in commit `ed54333992f6c678f58b00894c40807de9c5d87e`; rerun workflows are pending. No production send was triggered by these push events.


### 2026-11-20 — Opening-cover mismatch corrected after actual visual review
- Inspected the actual MP4 and contact sheet from render-only workflow run #548 (44725233631). The ayah overlay matched the approved open-bracket reference: mirrored gold ornaments, standalone divider, white Arabic, gold circular ayah number, English Saheeh International text, and no filled reading panel.
- Found the opening cover still used an old closed-frame cover archive, creating a visible double-title/double-frame overlap during its fade.
- Replaced that intro composition with the same first-scene full-bleed background and exact open-bracket title/divider geometry used by the ayah overlay. Preserved the existing 1.2-second intro, 0.8-second alpha fade, and audio start at zero. Added a regression test to guard against reintroducing the old enclosed cover.
- The reviewed sample was 33.332 seconds, 1080x1920, MP3 audio. Telegram reservation/send/history/sync were skipped; no Telegram video was sent. No Cron or TikTok action occurred.
- CI and a new render-only preview are required before visual approval.


- CI follow-up: the first run after the intro-cover change failed only because the regression test compared a JPEG-resampled background pixel for exact RGB equality; observed rounding was one level per channel (19,45,94 vs. (20,45,95)). Updated the assertion to allow a maximum two-level JPEG rounding tolerance. Renderer tests had otherwise passed. A fresh push-triggered validation/render-only run is pending.


### 2026-11-20 — User rejected current ornament and text spacing; reference match is on hold
- User reported that Arabic/English text appeared crowded/touching and the gold ornament did not match the approved reference. Treat this feedback as authoritative: the current hand-drawn ornament is NOT approved and must not be described as an exact match.
- Applied a narrow spacing correction only: moved the Arabic ayah block and its gold number medallion lower to a dedicated middle zone (center y=990), and moved the English translation to a separate lower zone (center y=1450). Updated the medallion regression probe accordingly. This is a candidate fix pending CI and visual inspection, not yet verified.
- Do not further improvise or redesign the gold ornament. Exact reconstruction requires the original approved reference image to be available to the implementation/review step. Keep the current ornament marked as a placeholder until it can be directly compared and reproduced.
- No Telegram delivery, Cron run, or TikTok publishing. Work remains on feature/telegram-review-notifications only.


## Deferred-ayah continuation implementation — 2026-11-20 (validation pending)

- User approved explicitly deferring Al-Kahf 18:19 and continuing with the next ayah, without cutting or speeding up recitation.
- Added `data/quran_deferred_ayahs.json` with exact reference `18:19`, measured processed duration `66.116s`, hard single-ayah ceiling `60s`, and the reason/status. This reference is not added to confirmed delivery history.
- Updated `src/build_quran_review_batch.py` to accept a separate deferred-reference ledger and exclude deferred ayahs when selecting the first unused contiguous suffix. Delivery history remains separate and unchanged.
- Updated Friday workflow invocation and its first-unused-ayah assertion to honor the deferred ledger; regular selection also receives the ledger. Added the data file to workflow path filters.
- Added regression coverage that a deferred Al-Kahf 18:19 is skipped and candidate selection resumes at 18:20. Existing Friday-selection expectations were updated to the new explicit selection-policy label.
- Relevant commits: builder `33d3a086e3bcfe79b28d2a768ea481adf1f73f27`; test `3b14d5694baae565692770eab615925761afe47a`; workflow `eae10c8161be4df3809a5270a35aa2ecc743700a`; ledger `5b5f2481ac23d7638a40ad583732ad31ae556066`. All on `feature/telegram-review-notifications`; `main` untouched.
- CI runs for the new changes were still in progress at the time of this update: Quran batch tests run `44770357208` (latest test commit) and inventory/render validation run `44770351393` (workflow change). No passing result is claimed yet.
- No Cron run, production Telegram send, delivery-history mutation, or TikTok publishing was triggered. Push-triggered validation is test-only; keep production scheduling untouched.
- Next: wait for the focused test run, inspect its result, then inspect the render-only inventory workflow to confirm it starts Al-Kahf at 18:20 and still respects the duration guard before any production execution.


### 2026-11-20 — Deferred Al-Kahf ayah regression fix verified in CI
- Inspected failed inventory workflow run `44780635541` (checked out older commit `26c83222b9a9f3a005da58d800dc4de3e6f89046`). The immediate blocker was two stale expected `passage_selection` labels in `test_build_quran_review_batch.py`; both expected the old non-deferred label while the implementation returned `first_unused_contiguous_suffix_then_40_second_duration_limit`. The catalog regression step stopped the workflow, so candidate selection, audio preparation, rendering, and Telegram delivery were all skipped. This is why no video arrived; it was not a Telegram delivery failure.
- Corrected both test expectations in commit `c75a0c5e4258bcc6b0c695b141aa22f0f9b68840` on `feature/telegram-review-notifications`. The dedicated Quran batch engine test workflow run `44781033154` on that exact commit completed successfully. Its test job is green.
- Re-inspected the active inventory workflow: push events render and upload review-only previews; Telegram reservation/send steps are gated to scheduled events or explicit workflow-dispatch send options. No production Telegram send was triggered during this investigation.
- The deferred ledger still contains `18:19` (66.116s, hard limit 60s), and the builder excludes deferred references from the first-unused contiguous suffix. The workflow's Friday assertion also excludes deferred references, so the expected next Al-Kahf start is `18:20` when no later delivery-history entry changes that sequence.
- Remaining validation: the inventory/render workflow has not yet been confirmed green on the latest commit, so do not claim a fresh MP4 was rendered or delivered. No Cron run, Telegram send, delivery-history mutation, schedule change, or `main` change was made.


### 2026-11-20 — Moving-background and review-render verification
- Fixed background selection in `src/render_quran_review_previews.py`: suitable moving clips now take priority over still photos; stills remain a fallback only when no moving clip can cover the complete original recitation. Added focused regression tests. Also narrowed the Arabic text layout width to preserve more clearance from the gold ayah medallion. Commits: renderer `22906552de74b79bc8859335f6586f397d4c05be`; tests `f8104ffa095eb2a8d29b02eec6a168cd9f8d9009`.
- Verified all three push-triggered workflows on the active branch completed successfully: inventory/render run `44786163039`; Quran engine validation run `44786158616`; background review run `44786158563`. All job steps completed without failed steps.
- Inventory artifact `quran-visual-review-samples` contains one real 1080x1920 H.264 review-only MP4 for Al-Kahf 18:20, duration 16.98s, with original MP3 audio. The preview report confirms moving-video background `pexels-mosque-waterfront-12536108` (40.725s source), the approved gold open-bracket title ornament and floral divider, cover fade settings (1.2s cover; 0.8s fade from 0.4s), and ayah visible/audio from t=0. The previously deferred 18:19 was skipped as intended.
- Visually inspected an extracted frame and the new-background Quran-overlay contact sheet. The moving-video background is used; the Arabic text and gold number medallion are separated in the inspected frame. Four newly integrated background sources were downloaded, cropped, and rendered as overlay review images; none was activated in production.
- Reference-driven layout preview artifact was also uploaded successfully. The focused engine validation and background review jobs passed.
- All artifacts are review-only: `production_approved=false`, `telegram_delivery=false`, and `auto_publish=false`. No Telegram send, delivery-history mutation, Cron run, or TikTok publishing was triggered. All work remained on `feature/telegram-review-notifications`; `main` was not touched.
- Next: continue visual review of the preview artifact and make any requested adjustments before enabling any production delivery. Do not treat this render as a Telegram-delivered or TikTok-published video.


### 2026-11-27 — Quran recitation/text synchronization rejected; strict correction required
- User reviewed the fresh Al-Kahf 18:21 render and rejected its synchronization: at times the reciter begins a phrase before the corresponding Arabic text appears; repeated recitation phrases are valid and must remain in the audio, but the on-screen Quran text must not advance out of sync.
- The current pause-snapping/proportional phrase timing is explicitly insufficient. It is not word-level alignment and must not be treated as a successful synchronization fix.
- Required behavior: preserve the exact canonical Uthmani ayah text and word order; align display changes to the actual spoken recitation, not proportional duration or silence boundaries alone; tolerate repeated words/phrases in the recitation without deleting or altering the original audio; keep the corresponding Quran text visible throughout repetitions and advance only when the reciter proceeds to the next canonical phrase. Never split a Quran word or omit/duplicate/rewrite Quran text.
- Work is restricted to the separate branch `fix/audio-text-pause-sync` and PR #10. Do not merge or alter `feature/telegram-review-notifications`, `main`, production Telegram delivery, Cron, backgrounds, visual design, captions, ayah selection, duration policy, or publishing.
- Validation must include a fresh review-only MP4 and frame/audio spot checks at phrase starts, pauses, and a repeated phrase. Unit tests alone or an FFmpeg silence-detection test are not sufficient. Mark synchronization unverified until the actual render has been inspected.
- Next implementation direction: replace pause/proportional timing with audio-grounded word/phrase alignment. Investigate a Quran-text-constrained aligner that can represent reciter repetitions as repeated audio spans while keeping the canonical displayed text unchanged; fail closed to a single complete ayah screen if reliable alignment is unavailable rather than showing mistimed partial text.


### 2026-11-27 — Replaced estimated phrase timing with Quran-specific word alignment (validation pending)
- Replaced the rejected FFmpeg silence/proportional timing helper in the isolated review renderer with `quran-word-align`, pinned to upstream commit `bfd2291eaaa58a3295276ed27c13b161ff1227f4`. Its code and `quran-asr-tiny` model are MIT licensed; the canonical Hafs word inventory is sourced from the King Fahd Complex and is not generated from speech.
- The renderer verifies that the displayed ayah's normalized Arabic words match the aligner's canonical Hafs word sequence before accepting timestamps. Each heard word event is mapped to its existing visual phrase group in audio order; backtracking/repeated phrases can therefore make the display return to the matching earlier group while the original MP3 remains untouched.
- Added strict coverage, timestamp, ordering, and confidence checks. If alignment is missing, low-confidence, or text mapping differs, the renderer fails closed to the complete original ayah and translation on one screen. It no longer falls back to proportional or silence-snapped phrase timing.
- Added regression tests for repeated-phrase backtracking and fail-closed behavior. The isolated workflow installs the pinned aligner and now requires Al-Kahf 18:21 to report `quran_word_alignment`; it will not accept the full-ayah fallback as a successful word-sync test.
- Commits on `fix/audio-text-pause-sync`: renderer `266e07e6d78c5c03cd95c4b18fd630b2b13ff035`; tests `92b5f57d30e8dae20312b23f73e6291bd4ab54bb`; pinned workflow dependency `e9698b9a458630b4fbc0e522f022fa348065c6c7`; alignment status metadata `89231ed9d417622ab59be107503d35f3dfe61122`; workflow alignment assertion `3d330f9f022bf48521c8993fb585f3c6f545996a`.
- Fresh review workflow run `46075423812` is in progress on the latest commit at log time. No render or synchronization success is claimed until its test, alignment, and MP4 steps pass and the actual output is inspected.
- Production branch `feature/telegram-review-notifications`, `main`, Telegram delivery, Cron, backgrounds, design, ayah selection, duration policy, and publishing remain untouched. PR #10 remains unmerged and requires user review.


### 2026-11-27 — Review workflow regression isolated and test fixture corrected
- The fresh word-alignment workflow run `46075423812` failed in the existing renderer regression suite before catalog build or MP4 render. The failing test mocked the FFprobe output for background media but did not mock the new per-ayah audio-duration probe; the latter therefore returned 0 and produced a zero-length display interval in the test command.
- Corrected only the affected test fixture to supply a valid 25-second ayah audio duration. This does not change production rendering behavior or the alignment algorithm.
- Commit: `f203be7d5489a6d8dde71a2bdc83d528d3435fa3`. Awaiting a fresh workflow run; the actual Al-Kahf 18:21 MP4 and synchronization remain unverified until render and audio/frame spot checks complete.
- Scope remains isolated to `fix/audio-text-pause-sync`; no merge, Telegram delivery, Cron, or publishing.


### 2026-11-27 — Isolated second CI failure to nondeterministic background test fixture
- After the audio-duration fixture correction, the renderer suite advanced further and exposed one existing test that depended on the live approved-background catalog. Its expected background IDs no longer matched the current catalog, so the test failed before the Quran alignment/render steps.
- Updated only that test to supply a deterministic three-video fixture with the same rotation expectations. No production background-selection code or visual assets were changed.
- Commit: `0a8029fdb1209978a2d2e1c412e0d4e8e7e7d736`. A new isolated workflow run is expected from this test-file push; actual alignment and MP4 review are still pending.
- Scope remains `fix/audio-text-pause-sync`; production branch, Telegram, Cron, and publishing remain untouched.


### 2026-11-27 — Test fixture metadata completed
- The next regression run confirmed the deterministic video fixtures needed the same `background_type: moving_video` metadata that the real catalog loader adds. The failure was isolated to the test fixture; no production code was implicated.
- Added that metadata to the three fixture entries in commit `3228ea8a05eebc4b39550193bf80d2ad82d967da`. Awaiting the next run before proceeding to the fresh Al-Kahf 18:21 render.


### 2026-11-27 — Tightened canonical word-order validation for repeated recitation
- Code review found that the first word-alignment validator checked complete word coverage and timestamp order but did not independently reject every possible canonical-word reordering.
- Added a sequence validator: normal progression must follow canonical Hafs word order; a backtrack is accepted only when the recitation then replays the intervening canonical words in order before resuming. Any unexplained reorder now fails closed to the complete-ayah display.
- Added a regression test where all words are present but words 2 and 3 are swapped; the alignment must be rejected. The existing repeated-phrase test remains the positive case.
- Commits: renderer `2d28d41706fb1ccd7ccff61610abe97209bf6c8c`; test `cac76a29d773415c069073776b9480165e5782d4`.
- A new isolated CI run is triggered by these commits. The earlier run `46076018505` was already rendering the fresh preview when this stricter validation was added; its output is not sufficient to validate the new sequence check. No synchronization success is claimed until the latest run passes and its MP4 is inspected.
- Production branch, `main`, Telegram, Cron, backgrounds, visual design, selection, duration policy, and publishing remain untouched. PR #10 remains unmerged.


### 2026-11-28 — Fresh Al-Kahf 18:21 review render completed
- Isolated workflow run `46076326024` completed successfully; all renderer regression tests, official catalog/audio preparation, one-ayah batch creation, fresh 9:16 render, report verification, and review-artifact upload steps passed.
- Artifact: `al-kahf-18-21-fresh-review-preview` (artifact ID `15235376485`); contains a fresh `56.033s` 1080x1920 MP4, six ayah display overlays, the original joined MP3, and a render report.
- Report confirms `text_audio_synchronization: quran_word_alignment`, MP3 stream-copy mode, no audio re-encode, `review_only=true`, `production_approved=false`, `telegram_delivery=false`, and `auto_publish=false`.
- Visual frame sampling confirms the renderer cycles through the six sequential ayah display overlays. The report and CI verification pass, but a human listening check of phrase starts, pauses, and any naturally repeated phrase is still required before calling the synchronization accepted. The preview is not approved for production.
- No merge. Production branch, `main`, Telegram, Cron, background/design policy, selection, duration policy, and publishing remain untouched.


### 2026-11-28 — User accepted Al-Kahf 18:21 synchronization preview
- User reviewed the fresh Al-Kahf 18:21 review-only MP4 and confirmed the result is satisfactory: “هكا مريڨلة، سجل وخليها هكا”.
- Record this preview's current Quran word-alignment behavior as the user-accepted reference for this isolated audio/text synchronization fix. No further timing or display adjustments were requested.
- Keep the implementation and visual timing as shown in the accepted preview; do not make speculative refinements.
- This is approval of the reviewed preview behavior, not authorization to merge PR #10 or activate production. PR #10 remains open and unmerged unless the user separately instructs otherwise.
- Production branch, `main`, Telegram delivery, Cron, design/backgrounds, ayah selection, duration policy, and TikTok publishing remain unchanged.


### 2026-11-29 — Background intake made repeatable; live rotation verified

- Audited the live daily path, not the separate manifest renderer: `.github/workflows/build-quran-audio-inventory.yml` → `src/render_quran_review_previews.py` → `src/quran_visual_history.py`. The daily renderer loads persistent visual history before selection; confirmed Telegram delivery records the chosen background IDs and pushes the updated history. The unresolved-delivery guard remains unchanged.
- Current live pool: 17 approved moving-video records + 41 allowlisted photo IDs = 58 backgrounds when all approved local photos pass validation. The six most recent delivery records contain 37 distinct background IDs and zero repeats. The existing six-delivery anti-repeat window is retained; no unnecessary selector rewrite or extra history store was added.
- Added `tests/test_background_rotation_history_integration.py`, simulating six sequential confirmed deliveries and checking that the live selector/history combination does not reuse IDs across those videos.
- Replaced the hard-coded auto-activation behavior in `.github/workflows/review-background-candidates.yml` with a generic preview-only workflow. It accepts explicit candidate IDs or selects all pending video candidates; runs focused background tests; renders the current approved Quran overlay; downloads/FFprobes candidates; creates 9:16 center-crop and Quran-overlay contact sheets; and uploads a small review artifact. It has read-only repository permissions and no catalog write, activation, Telegram, Cron, or publishing steps.
- Added `docs/BACKGROUND_INTAKE.md`. Updated candidate tests so adding staged entries does not require hard-coded catalog counts and pending candidates are explicitly excluded from rotation.
- Added five Pexels video candidates as pending only. FFprobe verified their actual metadata: snowy mosque 2160x3840/8.583s; empty mosque 2160x3840/8.600s; modern mosque 1440x2560/20.087s (corrected the earlier inaccurate 1512x2688 catalog value); forest waterfall 2160x3840/32.032s; illuminated night mosque 1080x1920/18.850s. All five still have `approved=false`, `user_approved=false`, `download_verified=false`.
- CI run [46305128356](https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/46305128356) succeeded on `46f7833258d5602a1f31158cc1d68ca40ff250fd`: all background intake/rotation tests, exact Quran overlay render, 5/5 downloads and FFprobe checks, review-only safeguards, and artifact upload passed. Artifact ID: `15327224483`. Report confirms 0 unresolved candidates, production disabled, and explicit visual approval still required.
- The contact sheets were inspected as still-frame previews only. No motion-level approval is claimed. No Telegram message, Cron action, production send/history update, or TikTok publish occurred. Production branch remains untouched pending review/merge.
- Next: user chooses which candidates, if any, are visually acceptable. Only then may selected candidates be activated; merge the safe intake workflow and pending catalog metadata without activating unapproved clips.

### 2026-11-29 — Background intake PR merged and production workflow passed

- Merged PR [#12](https://github.com/samiouess-ux/IslamicTikTokAutomation/pull/12) into `feature/telegram-review-notifications`; squash commit `351efadec90700c51e2a2c994b5000fc148c218d`.
- Production push-triggered preview workflow run [46305446859](https://github.com/samiouess-ux/IslamicTikTokAutomation/actions/runs/46305446859) passed end to end: all background tests, exact Quran overlay render, five candidate downloads/FFprobe probes, non-production safeguards, artifact upload, and cleanup.
- The five new Pexels candidates remain pending with all three activation flags false. Production report: 5 candidates verified, 0 unresolved, user visual approval required, production disabled.
- Confirmed the production visual history was preserved after merge: 37 deliveries; latest six have 37 distinct background IDs and no repeats.
- No Cron, Telegram send, delivery-history mutation, audio/text/design/cover, or TikTok publishing action occurred.
- Next: user reviews the contact sheets and selects candidates for explicit activation. Future video batches can reuse the merged preview workflow on the production branch; no new branch or agent is required.


### 2026-12-18 — Yasser provider-timestamp drift fix and regression verification

- Investigated production failure from run 50274337692: Al-Kahf 18:6 was deferred because the CTC onset (49.280s) preceded the Quran Foundation provider hint (56.140s) by 6.860s. The failure occurred during Yasser audio preparation, before rendering or Telegram delivery; it was not a Telegram or Cron outage.
- Updated `src/prepare_quran_review_batch_audio.py` on `feature/telegram-review-notifications`: provider timestamps are now treated as search hints, while acceptance remains bounded to a context crop and depends on the existing independent CTC checks for the complete canonical ayah and neighboring-word consensus. Large drift is logged for diagnosis. The 1.5s provider-start rejection is no longer used as a second conflicting gate; no audio is trimmed and no ayah is skipped by this change.
- Added regression coverage in `tests/test_prepare_quran_review_batch_audio.py` for the observed late provider-window case (18:6, CTC onset 49.280s vs provider hint 56.140s), asserting that the complete resolved ayah file and alignment offset are retained.
- Commits: implementation `714eef8`; regression test `ff71fec501906558e17ddc8a967c28629c806548`.
- GitHub Actions run `50275485884` (Quran batch engine tests) completed successfully; its full job, including compile, Quran catalog/batch/visual tests, reference layout render, and safety checks, passed.
- Push-triggered review-only run `50275485896` has passed official archive checks, background eligibility checks, complete Saheeh and Uthmani corpus checks, exact-key 6,236-verse join checks, the full Quran catalog regression suite, Tunisia day detection, reciter selection, and candidate selection. At log update time, its Yasser/Maher audio-preparation step is still running; fresh preview render and artifact inspection remain pending.
- This push-triggered workflow is render/review-only: its Telegram reservation, send, delivery-history and failure-notification conditions do not run for a `push` event. No video was sent to Telegram, no Cron was changed, and `main` was not touched.
- Do not declare production fully repaired until the current audio-preparation step completes and the resulting preview/report is checked. Next: inspect run `50275485896`, confirm the drift regression passes in the workflow, then verify the actual review MP4/audio-text synchronization without sending it to Telegram.
