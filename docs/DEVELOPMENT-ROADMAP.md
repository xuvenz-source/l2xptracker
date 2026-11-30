# Quality and reliability roadmap

Approved 30 November 2026 (Australia/Melbourne). This is the durable project development plan for work without the user's gaming PC. Update the checklist and evidence links as work is verified; do not mark a phase complete merely because a PR exists.

## Phases

- [ ] 1. Consolidation and stability: audit PR ancestry and current CI; reconcile outstanding work; audit duplicate/obsolete code, exception boundaries, start/stop/pause/resume/shutdown and HUD fault isolation. Exit: clean baseline and applicable tests passing.
- [ ] 2. OCR accuracy and regression testing: native Tahoma rasterisation, ambiguous digits, OCR/pixel consensus, known failure fixtures (including 362 vs 382 XP where evidence permits), duplicate and missed messages, confidence and diagnostic archive replay. Exit: measurable results and conservative review of ambiguity.
- [ ] 3. Updater and installation: bridge compatibility before removing legacy helper, delta downloads, integrity, rollback, interrupted updates, obsolete-file cleanup, channel switching, diagnostics preservation, progress/errors. Exit: simulated failures preserve a working install and data.
- [ ] 4. Session and data integrity: crash recovery, atomic saves, backups, parent/child merging, correction recalculation, archive validation, settings migration, opt-in diagnostic retention. Exit: recovery and calculation tests.
- [ ] 5. Performance: benchmark capture, redundant OCR, idle work, HUD refresh, history caching, bounded memory, startup and redraws. Exit: measurable improvements without recognition or responsiveness regressions.
- [ ] 6. Interface and themes: Classic and Prestige parity, typography, spacing, DPI/resize, navigation, settings search, help, history drag/drop, HUD controls, empty/error states and onboarding. Exit: functional parity and layout checks.
- [ ] 7. Farming analytics: location profiles, comparisons, net profit, peak/rolling efficiency, loot contributions, monster/party statistics, progression forecasts, filtering. Exit: deterministic calculation tests on synthetic sessions.
- [ ] 8. Experimental release: isolated reviewable branches, regression/integration/failure tests, Windows packaging, experimental release candidate, live gameplay validation on user's PC, then stable promotion. Exit: live validation and release checks.

## Development rules

Keep Stable protected; do not publish merely to consolidate development work. Every fix should have a regression test where practical. Never invent OCR rewards or silently resolve conflicting valid amounts. Preserve user data and diagnostics; recognition remains passive and screen-based. Maintain theme parity, benchmark performance and report changes, test results and blockers. Do not commit private diagnostic captures or personal databases. Distinguish CI/synthetic verification from real gameplay and clean-PC validation.

## Phase 1 — initial audit, 30 November 2026

Baseline: Experimental v0.63.5, commit 04265f3eb51a1be8fc62678bbc3bfcc3de569955; main b9b25b2fe351030a7a8c8f2de6a1ad6995f0f469. [Windows run 46277557406](https://github.com/xuvenz-source/l2xptracker/actions/runs/46277557406) succeeded: unittest discovery, benchmarks, portable smoke build and experimental publishing. Optional installed-Tahoma calibration has continue-on-error; the run is not proof of live accuracy.

- PRs #1, #3, #5–#10 closed/merged (some through integration branches).
- PR #4 is open but its head 4d58977fe031082aed9604715898fdcdec8e3407 is an ancestor of Experimental (52 commits ahead, zero behind at audit). No duplicate merge; review later edits before closing the administrative PR.
- PR #2 research branch is divergent (146 Experimental-only, two research-only commits at audit). Experimental already contains GDI/engine-comparison tools and CI; compare the remaining research changes in Phase 2 rather than blindly merge.
- Initial defect: PresentationGuard failure/recovery reporting callbacks can raise out of the fault-isolation boundary. Add focused tests and harden the reporting boundary.
- Next: audit session start, stop, pause, reset, close and worker completion; inspect whether UI rendering can interrupt event accounting/checkpointing; verify remaining stability tests and obsolete code before changing behavior.

Phase 1 remains in progress. Windows live-game validation remains pending.

### Phase 1 — second pass, 30 November 2026

- [x] Initial roadmap and reporting guard changes passed [Windows CI run 46278641201](https://github.com/xuvenz-source/l2xptracker/actions/runs/46278641201) for commit 8983fc556593b6d8168619c8510d34cad8e0ef95.
- [x] Inspected worker startup, pause/resume, stop/reset, close and inbox completion paths.
- [x] Fixed activity log failure path: normal/template reward and gap records are committed before optional display; partial/uncertain messages also use the presentation guard. A broken log cannot interrupt the remaining FIFO drain solely through an append failure. Display lines during cooldown may be absent from the live widget; raw session evidence is retained.
- [x] Review display failure no longer interrupts checkpoint/finalisation; stale review lists retry without new OCR input.
- [x] Guarded pause/resume activity notification and initial dashboard refresh.
- [x] Added two regression tests for mixed reward/review/gap drain, final save, review recovery, and pause/resume despite a failed widget.
- [ ] New commits need full Windows CI confirmation. No release or version bump.
- [ ] Remaining audit: split mandatory statistics from optional table rendering in refresh_totals; verify startup failure before worker creation, completion markers, final save failure, shutdown and checkpoint-error reporting. Avoid masking persistence or accounting errors with presentation guards.

### Third pass — preparation for return to PC

- Phase 1: the second pass passed [Windows CI run 46344745631](https://github.com/xuvenz-source/l2xptracker/actions/runs/46344745631) at 50704367ad3e78347acb6e016fea5ac151fb2648. Derived reward reports are now updated independently of optional reward-table rendering; failed table refreshes retry without new OCR input. A failed quiet checkpoint reports to diagnostics and the guarded activity log without converting a write failure into success. Two focused regression tests added; new CI pending.
- Phase 2: recognition benchmark now separately reports agreement, conflicts, baseline-only, candidate-only and both-abstain cases, retaining the existing ground-truth outcome counts. A synthetic regression checks that an unlabelled candidate is not counted as a correct recognition. No change to live recognition or thresholds. Still need held-out real game evidence, ZIP replay and Tahoma research reconciliation.
- Phase 3: added an updater regression for failure of the second installation rename, requiring recovery of the original install and preservation of the staged package without launching it. Existing coverage includes persistent/transient locks, launch rollback, channel switching, checksums, and diagnostics preservation. Power loss during the two-rename window, migration compatibility and real Windows upgrade testing remain open.
- Phase 4: checkpoint failure handling improved as above; existing SQLite transaction, archive validation, backup and merged-report tests remain the baseline. Crash recovery and evidence retention policy still require audit.
- Phase 5: existing synthetic benchmarks cover incremental statistics, history, review classification, HUD cache and recognition. Latest previously verified CI passed; no new runtime speedup asserted. Need real capture/CPU/memory measurements.
- Phase 6: existing Classic/Prestige and light/dark theme support retained. No new design or layout change in this pass; DPI and visual parity need desktop validation.
- Phase 7: existing derived statistics and merged-history parity tests retained. New location profiles, comparison UI and rolling/peak efficiency remain future work.
- Phase 8: keep PR #11 draft until its exact head passes CI and review. Do not promote or publish based on old results. Use the candidate portable artifact for live validation; no version bump or publication in this pass.

### Return-to-PC validation

Follow docs/RELEASING.md: obtain server permission, back up settings/history, close other tracker instances, extract a verified candidate full ZIP into a separate writable folder, disable automatic updates for the test. Separate installation still shares the local archive. Validate both themes and HUDs, session start/pause/resume/tab-out/reset/stop/reopen, match visible XP/SP/Adena against counted rewards (including repeated identical rewards), inspect review corrections, confirm optional automatic evidence ZIP in diagnostics, then verify upgrade/rollback on a disposable installation. Capture diagnostics privately if a discrepancy occurs. Do not call the eight phases complete before their individual exit criteria are met.

### Fourth pass — session lifecycle and maintenance

- Prior exact-head CI [46347638396](https://github.com/xuvenz-source/l2xptracker/actions/runs/46347638396) passed unittest, benchmarks and portable build. The test job's verbose output reports 627 tests, 627 distinct test IDs, zero duplicate discoveries and one skip (626 passed). This verifies that the prior duplicate-discovery defect has not recurred at that baseline.
- Worker setup now clears old evidence before preparing new session metadata; if preparation fails before either thread starts, it signals both completion markers and stops capture, allowing ordinary finalization rather than leaving the app indefinitely waiting.
- One-shot startup/stop/close control updates are attempted independently; widget failures cannot suppress the next control update or HUD cleanup through those paths. Log clearing restores read-only state in a finally block.
- Final player-status failure no longer prevents the session checkpoint; ongoing optional player status updates use presentation fault isolation. Shutdown after successful saving tolerates native HUD close failure.
- Six regression tests added: worker preparation failure, independent stop controls, close despite a broken start button, final HUD cleanup fault, final save despite player-status failure, and log-clear state restoration.
- New exact-head Windows CI remains required; no version change or release. Duplicate test discovery audit completed, broader dead-code audit and startup/finalization edge cases remain open. Live gameplay verification is still needed before declaring the candidate gameplay-verified.

### Fifth pass — finalization and targeted maintenance

- Previous exact-head [Windows run 46348209448](https://github.com/xuvenz-source/l2xptracker/actions/runs/46348209448) passed. 633 unique discovered tests: 632 passed, zero failures, one skip (supplied status-pixel OCR test: Tesseract not on PATH in the unittest job). Portable build and packaged OCR smoke test passed separately; do not treat the skipped pixel test as verified.
- Finalization now saves the session even if the optional OCR evidence finalizer unexpectedly raises. Reset and automatic close are cancelled on evidence failure; failed final saves cancel reset. Status notification failures cannot interrupt a successful reset or hide a failed save return value.
- Protect remaining early-start review/table/status widget operations and SP initialization display path; reuse log/review clearing helpers for archived-session restoration and deletion. Removed two repeated unguarded log-reset sequences. No speculative deletion of potentially used functions, no schema changes.
- Four new tests exercise evidence failure during reset/close, status failure after save, and failed-save reset cancellation. Latest candidate CI pending; no publish or merge.
- Phase 1 offline work is approaching its release gate; do not mark it fully complete until exact-head CI is successful and remaining risks are assessed. Broad dead-code deletion is not a requirement; retain uncertain code rather than risk regressions. Known remaining limitations: a process/power interruption is outside these widget fault tests, manually starting another session after an evidence-export failure can replace in-memory evidence (Phase 4), and live game/Windows desktop behavior is not verified.
- After CI, request a focused gameplay validation: use the candidate artifact per docs/RELEASING.md, start a session, record a few rewards, pause/resume using HUD, tab out/back, reset with buffered OCR, stop and reopen saved history, confirm evidence if enabled, then close. Report only mismatches, crashes, or warnings and relevant redacted diagnostics. No additional OCR images are necessary for this lifecycle validation unless recognition itself fails.

### Combined Phase 1 and depleted HP/MP calibration candidate — v0.63.6 Experimental

Owner requested publishing PR #11 together with PR #12 for gameplay validation. Both separate heads passed Windows CI ([Phase 1](https://github.com/xuvenz-source/l2xptracker/actions/runs/46348623812), [player frame](https://github.com/xuvenz-source/l2xptracker/actions/runs/46350677108)). PR #12 was retargeted and merged into PR #11 at 9910d5747b9bb17c7142956bc01ba6cb6e4d9344. Its calibration change uses dim HP/MP track geometry when coloured fill is depleted, rejects truncated tracks, retains verified fallback and requires valid level/XP readings before replacing bindings. Both near-empty and full tracks need live confirmation.

The owner approved Experimental publication for testing, subject to the combined Windows workflow and portable smoke test. Stable stays unchanged. Phase 1 live validation remains open; report session lifecycle failures and calibration failures (include player-frame screenshots with visible bar boundaries and current HP/MP, redacting character identity where desired). Do not promote to Stable without live validation.

### v0.63.8 Experimental — recognition and progression reliability

Owner approved a combined Experimental release of PRs #13, #15 and #16. Their individual test jobs passed before integration. Retargeted #13 and #15 to the #16 branch and merged both without conflicts. This release preserves explicit OCR evidence opt-in across launches and reports skipped exports; adds conservative complete-mask recognition for observed Small Soulshot and 16-pixel 321 XP / 12 SP rows; initializes automatic progression from verified Auto-fit readings; and adds aggregate player-status outcome counters and retriable worker startup. No relaxation of generated Tahoma thresholds or general digit substitution. Prior 6/8 Adena conflicts remain outstanding. Combined Windows tests, portable smoke build and release integrity checks are required before public availability. Stable remains unchanged. Live validation: re-run Auto-fit player and save without manual entry, confirm level/XP updates and both forecasts after sufficient rewards and active time, enable evidence once before starting, stop and verify ZIP export, restart and confirm opt-in persisted, export Tahoma report if recognition issues recur. Replay fixtures are not held-out accuracy evidence.

### v0.63.9 Experimental — filled XP bar and chat evidence

Owner approved combined publication of PRs #17 and #18. PR #17 passed its individual Windows test job; #18 initially failed one pipeline replay because a malformed Soulshot string parsed as a different consumable. Corrected only the exact observed Seulshot alias in the complete-mask fallback and added tests for genuine grade/item conflicts and absent pixel verification. Retargeted #18 and merged into #17. Combined Windows tests and verified portable packaging gate public publication. Includes near-neutral foreground recognition for XP digits over lavender fill and the latest verified Soulshot/Wisdom Chain masks. Live validation still required; screenshot-derived and chat replay fixtures do not establish unseen accuracy. Earlier Adena 6/8 ambiguity remains open. Stable unchanged.

### v0.63.10 Experimental — XP calibration, monster learning and chat recognition

Owner approved combined publication of PRs #19, #20 and #21. All three individual Windows test jobs passed before integration. Retargeted #20 and #21 and merged into #19 without conflicts. Adds a colour-isolated XP OCR fallback with complete percentage consensus and conflict rejection, explicit native XP crop export, confirmed activation of learned monster signatures and their active roster/matching settings across sessions, and distinct verified Wisdom Necklace/Chain and Soulshot recovery. Existing historical kills are not reassigned; known player level and party/solo context plus ambiguity safeguards remain required. Combined Windows tests and verified portable packaging gate public publication. The actual repeated XP calibration failure still needs live verification, with native crop export if it recurs. Earlier Adena 6/8 and latest 120/129 conflicts remain open. Stable unchanged. Evidence replays and observed timing are not controlled unseen-accuracy or performance benchmarks.

### v0.63.11 Experimental — shared XP digit and chat evidence

Owner approved combining PRs #22 and #23. PR #22 passed its individual Windows test job; #23 individual CI was in progress when integrated into #22. Reuse the existing verified fixed-status digit 3 at both XP recognition thresholds, preserving clipping and consensus guards. Add exact dual-mask recovery for the observed 292 XP / 11 SP, 133/139 Adena and two No Grade Soulshot variants, with a narrowly scoped observed OCR alias. Combined Windows tests and portable package verification gate publication. No general digit substitution or threshold relaxation. Prior unrelated Adena conflicts remain open. Live validation: Auto-fit player frame, confirm XP percentages containing 3 and automatic HUD progression, check learned monster matching, and collect normal chat evidence. Replay fixtures are not held-out accuracy measurements. Stable unchanged.

The initial #23 Windows replay failed for two Adena fixtures: their synthetic pixels stopped at 195, below the palette's 215 routing threshold. Restored the actual evidence's third yellow palette mask in the fixtures, with explicit row-group assertions, without changing live recognition. Corrected combined CI must pass before publishing assets.

### v0.63.12 preparation — recognition reliability pass (owner approved)

- Starting point PR #24 head e9388e6fa1956fa5248549bb534898fb43609ab3 passed Windows CI (46377510740). Latest supplied v0.63.11 archive had configured pitch 16, measured alignment [18,13,true] and 18-pixel rows. The capture code deliberately allows confident measured lattice changes and reprojects the previous frame; no evidence of a faulty lattice in this sample. Do not force a configured pitch or crop complete rows to 16.
- Extend Small Adena character recognition to both 16 and 18 pixels, merging exact word/digit variants by threshold from the existing earned/obtained libraries and verified 143/135 Adena glyphs. Require complete currency grammar, strict geometry, unique digit labels and agreement of both thresholds. Preserve older successful paths and reject conflicting candidate results. Replay both source rows and synthetic 134; not held-out accuracy.
- Recover the three latest No Grade Soulshot review rows via two distinct verified saturated full-line pairs at both pitches. Retain grade and clipping guards. Windows run 46378427293 passed including these replay tests.
- Distinguish unavailable, invalidated and failed player-status captures from unreadable glyphs. Former code double-counted unsuccessful capture results as both unreadable. Retain last verified progress and stale indicator; clear obsolete capture issue on calibration/binding changes. Windows run 46378553917 passed these changes and tests. Actual capture availability has not been improved by this reporting change.
- Avoid a redundant baseline recognition scan when experimental Tahoma abstains; new test checks that baseline is not called. Add experimental Small XP/Adena aggregate rejection counters (unsupported geometry, edge pixels, glyph height, word/digit spacing, unknown words/digits, ambiguous digit labels and threshold conflict). Counts are attempts, not events; no extra pixels or values saved. No runtime generated-font threshold change.
- Remaining: verify final combined CI, investigate genuine player-status availability/level-up behavior and cross-session monster identification in live game, broader held-out reward tests and Tahoma rasterisation. Existing learned-signature activation/persistence remains unchanged; no new claim of live persistence. Older unresolved Adena conflicts remain in review. No release, version increment or changes to Stable/Experimental during this pass.

### v0.63.12 Experimental — release gate

Owner authorized publication once ready. Functional candidate b45fe9c15666a0785509be567fcea859402dab73 passed Windows test run 46378762536: 695 unique tests, 693 passed, zero failed, two skipped (Tesseract absent from unittest PATH). Includes historical regressions, Small XP and Adena digit reordering/spacing at 16 and 18 pixels, Soulshot replay, capture diagnostic separation, Tahoma abstention optimization and rejection counters. Bump Experimental version to 0.63.12 and publish only through the existing test/build/package/checksum workflow; do not bypass gates. No additional recognition threshold or capture alignment change. Live validation: 292 XP / 11 SP at varied backgrounds, Adena and Soulshot totals, automatic level/XP and HUD forecasts, monster matching across sessions and end-of-session diagnostics. Actual player capture availability and earlier unmatched Adena conflicts remain open; replay tests are not unseen accuracy estimates. Stable unchanged.
