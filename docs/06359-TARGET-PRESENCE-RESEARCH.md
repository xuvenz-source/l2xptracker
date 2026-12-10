# 0.63.59 — Offline target presence and attribution research

Starting point: published 0.63.58 experimental commit 30400a29d3f1278d590343efe464efdbe0e23ae5. Publishing run 48484664022 passed Windows tests, portable build, experimental publication and the existing three-release retention step. Do not change the experimental branch during testing.

## Two-icon positive presence witness

All reviewed captures use a 160x45 frame and name rectangle (19,4,125,18). The left gold icon and right close icon are distinct from the name and red fill. Inspect rectangles (2,7,15,13) and (144,7,11,13) using channel bounds r>=t, g>=t-25, b>=t-70, t=150 and 190. Required bits are the intersection of the 20 visible 0.63.56 training frames 262..281; allowed bits are their union. Require all four masks to contain every required bit and no bits outside their allowed envelopes. No translation, scaling, fuzzy repair, learned name, health or death inference. A mismatch is unknown, not absence. The threshold choice and rectangles were researched offline; these are fixed retrospectively evaluated cohorts, not a blind prospective trial.

Actual SHA-bound replays of the three retained bundles:

| Cohort | Visible witness | Visible abstention | Absent abstention | False witness |
|---|---:|---:|---:|---:|
| 0.63.56 training/control (262..293) | 20 | 0 | 12 | 0 |
| 0.63.57 03:05 (550..584 retained) | 8 | 1 | 23 | 0 |
| 0.63.57 04:21 (2208..2262 retained) | 15 | 0 | 17 | 0 |

Later cohorts: 23/24 visible witnesses, all 40 absent captures abstain. Frame 552 has three extra high-threshold left-icon bits; it remains a control, not a new training example. Counts are correlated retained captures, not independent gameplay sessions or accuracy rates. Both filled and empty-red visible frames are covered. No target absence, kill or target-loot authority.

## Offline replay and composition

The witness can be composed with the existing TargetRecognition presence interface. Run:

`python target_icon_replay.py <0.63.56-bundle.zip> docs/evidence/06356-target-icon-labels.json --training`

This verifies the exact original archive digest, positive IDs and reproduced packed envelope. For later bundles use their existing SHA-bound target label documents without --training. Optional --native-names compares the existing staged followup native name candidate with and without the icon gate. The gate can only withhold a candidate, not manufacture or repair one. Name gating was tested with injected candidates; the combined full current native pipeline was not locally executed because the source ZIP predates those changes. No live scheduler, persistence, reward recognition or kill tracking changes.

54 focused local tests passed, including eight new tests for envelope reconstruction, invalid geometry, changed pixels, bright/blank frames, both-icon requirement, presence/name composition, real synthetic ZIP replay, digest mismatch, unknown sample handling and gated name scoring. Original evidence replay used the older local source checkout plus the new code; the committed new modules/tests/label file match the tested blobs. Full Windows CI must confirm the current branch. No version bump or release publication.


## Composed target reader and duration-aware replay

The initial eight-commit branch passed Windows CI run 48487888399. The new offline frame_candidate function first requires the two-icon positive witness, then invokes the staged narrow-gap native name reader. Unknown presence does not dispatch name recognition; missing, malformed, ambiguous or failed name reads remain unknown, even with positive presence. The result is a candidate, never verified live identity. The diagnostic comparison still deliberately runs the ungated name reader on every labelled capture, using the same native name implementation.

The new interval audit compares independently validated confirmed timelines using a linear two-pointer sweep and exact integer microseconds, partitioning duration into matching name overlap, conflicting name overlap, candidate-only and reference-only time. Names are compared case-insensitively as in target history; frame-level confirmation metrics retain their existing policy. Zero-length intervals count but contribute no duration. No gap interpolation, reward inference or death events.

Actual replay on the 96 raw frames from all three supplied archives, using the original source snapshot plus the relevant native target reader changes reconstructed locally:

| Cohort | Ungated correct names | Gated correct names | Reference confirmed seconds | Ungated matching seconds | Gated matching seconds |
|---|---:|---:|---:|---:|---:|
| 0.63.56 training/control | 20/20 | 20/20 | 36.610782 | 36.610782 | 36.610782 |
| 0.63.57 03:05 | 9/9 | 8/9 | 10.053887 | 10.053887 | 6.041147 |
| 0.63.57 04:21 | 13/15 | 13/15 | 6.040761 | 4.026912 | 4.026912 |

No wrong names, conflicting duration or candidate-only duration in either comparison. All 52 absent controls abstain. Frame 552 is the only name withheld by the icon gate; its loss also interrupts confirmation on the next capture, costing 4.012740 seconds of matching interval duration in the 03:05 bundle. The 04:21 reference-only time of 2.013849 seconds reflects the existing novel-name abstentions, not icon mismatch. These short retained intervals are not complete gameplay durations, and the name corpus includes trained and repeated samples.

The composed reader exactly matches the gated diagnostic result on all 96 captures. Actual native name dispatches: 20 + 8 + 15 = 43 instead of 96 in the deliberately ungated comparison (55.2% fewer calls); not a measured CPU saving or a reduction from published live behavior. A synthetic seven-frame scenario explicitly shows one unknown presence breaks a five-second confirmed interval into two one-second confirmed intervals rather than bridging the uncertainty.

75 focused local tests passed, including eight new tests for duration partitions, microsecond precision, overlap validation, continuity interruption, real foreground name masks, skipped dispatch and error isolation. All six modified/new source/test files match their locally tested blobs. The current source snapshot remains older than the entire branch: the staged target pair file matches its Git blob, and relevant weak-edge support was reconstructed locally; full current-head Windows CI remains required. No live scheduler, archive write, reward association policy, version bump or publication.


## Guarded native capture lifecycle (offline)

The previous 16-commit head passed Windows CI run 48488787540. NativeTargetLifecycle reuses the existing calibration, guarded capture, session and optional evidence handling, but invokes the composed icon/name reader synchronously on each caller-scheduled observation. It never submits an OCR job, installs a timer, writes the archive or replaces the existing asynchronous OCR worker path. Eligibility revision and capture freshness are checked before and after native recognition; changed or stale results cannot enter the timeline. A nonincreasing monotonic capture clock is rejected, and a gap over MAX_GAP_SECONDS interrupts continuity even when wall timestamps appear contiguous. Unknown presence/name interrupts continuity; two distinct matching observations are still required. The existing strict interval attribution policy is unchanged.

Run `python target_native_lifecycle_replay.py <bundle.zip> <sha-bound-labels.json>` for each previously reviewed archive. The replay uses a simulated window/desktop and clock, supplying original retained pixels to the actual guarded capture path. Explicit interruptions preserve missing sample IDs, changed geometry and wall-clock gaps. No live capture or processing-time measurement. All three replays reproduce exactly the previous gated candidate spans: 32 samples each, native name candidates 20/8/13, unknown icon observations 12/24/17, name abstentions 0/0/2, confirmed observations 19/5/6, candidate intervals 1/2/4, matching duration 36.610782/6.041147/4.026912 seconds, zero conflicting or candidate-only duration, zero OCR submissions. These are the same retained training/evaluation samples, not additional independent evidence.

Synthetic end-to-end attribution test: three original personal XP events totaling 600 XP, 20 Adena and two Thread. 400 XP and 20 Adena fall within defensible target intervals; 200 XP and the two Thread remain explicitly unattributed. All three estimated-kill events and original rewards are conserved. No observed enemy-death claim, persisted statistics or changed association rule.

168 selected local target tests passed, including eight new lifecycle/replay tests; all five modified/new source/test Git blob hashes match locally tested bytes. Local checkout remains older than complete current head with relevant reconstructed target modules; temporary mss tripwire and simulated window do not validate Windows capture. Latest head needs Windows CI; no live wiring, version increment or release.


## Target bar palette and adjacent visual transition audit

Previous 22-commit head passed Windows CI run 48489691466. The new offline bar witness requires the fixed two-icon positive presence gate and existing red geometry, then independently checks row-specific RGB envelopes for the filled and dark parts of the 150-column track (rows 27..30, columns 6..155). The frozen min/max envelopes derive only from visible 0.63.56 frames 262..281 and can be exactly regenerated from the SHA-bound training cohort. A fully compatible track returns a rendered column count, not calibrated numeric HP. Empty track requires the complete dark palette; no-red alone is insufficient. A valid red prefix with an incompatible dark tail is explicitly partial (no complete track count); unknown geometry, icon or palette otherwise abstains.

Run `python target_bar_witness_replay.py <bundle.zip> <sha-bound-target-labels.json>` with `--training` only on the 0.63.56 archive and reviewed training labels. Actual original archive results:

| Cohort | Filled track | Empty track | Red prefix only | Visible unknown | Absent unknown |
|---|---:|---:|---:|---:|---:|
| 0.63.56 training/control | 16 | 4 | 0 | 0 | 12 |
| 0.63.57 03:05 | 3 | 1 | 1 | 4 | 23 |
| 0.63.57 04:21 | 6 | 0 | 2 | 7 | 17 |

Later full track witnesses 10/24, partial red prefixes 3/24, unknown 11/24; all 40 later absent controls abstain. Across all 96 retained captures, 30 complete track witnesses, three partial, eleven unresolved visible, 52 absent abstentions. Later brighter dark-tail variations are deliberately not folded into the original envelope. These are visual geometry/palette coverage counts using previously reviewed target presence labels, not independent numeric HP accuracy labels or independent gameplay sessions.

The transition audit requires adjacent retained sample IDs, strictly increasing timestamps within 2.5 seconds, identical calibrated geometry, the same independently decoded name and two complete track witnesses. Unlabelled, unknown, incomplete or changed-name observations do not bridge gaps. The original training sequence has nine decreases, seven unchanged, two increases and one red-to-empty transition (frame 277 at 00:37:17.503163, nine columns; frame 278 at 00:37:19.536142, zero columns). Each later cohort contributes one unchanged pair; no other red-to-empty transition is established under this strict rule. The two increases are not proof of healing or target replacement. Same-name selection is not unique enemy identity.

Original 0.63.56 manifest chat row-13 records a Soulshot line at 00:37:16.742403; row-09 records an accepted partial 1622 XP reward with conflicting SP at 00:37:20.360463, 0.824321 seconds after the empty-track observation. This is an interesting temporal coincidence, not proof of a kill or reward attribution. The retained chat evidence is selective, not a complete original event ledger; there is no authoritative per-enemy death label. Neither visual changes nor these chat records alter the existing session attribution policy.

174 selected target tests passed locally, including six new tests for complete/partial/empty track states, palette mutations, absent/bright controls, training bounds, transition discontinuities and SHA-bound replay. All three new source/test blobs match the locally tested files. Tests used the earlier source snapshot with reconstructed target changes and the temporary capture tripwire; actual Windows capture and latest combined CI remain unverified. No live scheduler, HP percentage, kill accounting, version increment or release change.


## Visual reward correlation and inventory artwork management

The previous 26-commit head passed Windows CI run 48491008488. Visual transition reports now carry the exact original capture timestamps. The new read-only target_reward_correlation audit compares red-to-empty transitions with personal original XP/SP rows in the interval strictly after the final nonempty observation through two seconds after the empty observation (inclusive). This two-second research parameter is not validated game timing. Sorted timestamps and binary searches retain original event indices, including duplicate timestamps; multiple eligible rewards, overlapping visual transition windows, invalid reward amounts and untimed competing XP rows withhold a unique match. Partial rewards remain partial. The supplied ledger defaults to incomplete/unknown; a caller-declared complete ledger is not independently verified. Neither result authorizes a death, association or archive write.

Reproduce via `python target_reward_correlation.py <bundle.zip> <sha-bound-target-labels.json> <events.json>`, where events.json contains the original seven-field reward row array. Never use --complete-ledger for selective diagnostics. For the original 0.63.56 bundle, reopened manifest samples contain five xp_partial entries (row-01,03,04,05,09), each with one capture_batch timestamp and an explicit 1622 XP / unknown SP accepted partial text. A local read-only reconstruction of those five diagnostic records into the audit row shape, not an original archive ledger, returns one unique_in_retained_subset result: frames 277→278, row-09 (index 4 in that reconstruction), offset +824321 microseconds, reward_fields partial. No kill or complete-ledger inference; the original archive and its records are untouched.

Inventory artwork: the existing loot grid now offers a per-tile context menu with assign/replace and remove assignment, reachable by right-click or focused Shift+F10/Menu key. A removal requires confirmation and revalidates the displayed item. Atomic manifest publication removes only the selected normalized mapping; other mappings, shared PNG bytes, source files, exact item quantities and reward history remain untouched. Invalid/ambiguous manifests refuse modification, a missing assignment is a no-op, and failed publication preserves the prior manifest. No automatic asset cleanup, downloads, bundled game artwork or guessed item IDs. Menus are created lazily once per tile and retained until the tile is destroyed, not destroyed immediately on posting. Existing callers without a remove callback keep the previous import-only interaction.

Local regression: 179 target tests plus 22 inventory tests passed (201 total), including ten new correlation and artwork tests. All six source/test changes matched the locally tested Git blob hashes. The local checkout is the older supplied snapshot with relevant reconstructed target modules; UI callbacks and menu location were tested using mocks, not interactive Windows Tk. Full current-head Windows CI and live visual validation remain required. No target capture scheduler activation, authoritative kill attribution, version increment or new release.


## Unfiltered session and character association coverage

Previous 33-commit head passed Windows CI run 48492387657. The target history window now computes one read-only association coverage projection on successful archive refresh, using the original deduplicated report rows before text, target, item or unattributed-row filters. The session scope displays associated/total personal XP/SP events and associated/total personal Adena/item events separately; the selected row displays the same denominators for its character identity group across the full scope. Partial XP/SP events retain their original counting semantics. Named character groups use the existing case-insensitive key; mixed/unknown groups retain distinct original-session identities. Legacy sessions contribute unattributed events and empty reports display 0/0, never a fabricated success rate. Coverage is not a kill accuracy measurement, a percentage of total XP/loot units or confirmed enemy death count.

The projection uses already aggregated rows (one linear pass) without extra archive queries, and no recalculation on filter changes or selection. Failed refresh preserves the earlier report, scope and coverage; clearing selection clears character coverage; destroying the window releases the projection. No new persisted fields or changes to event attribution, archive payloads, scheduler or artwork.

Local tests: 183 selected target tests and 22 inventory tests passed (205 total), including four new coverage tests. The first focused run exposed a missing mock window on the simulated failed-refresh path; the fixture was corrected and rerun. All three source/test Git blobs match the tested bytes. Local checkout is an earlier source snapshot with reconstructed relevant target code; the three changed files are exact matches to the repository after patching. Local imports use the existing temporary mss capture tripwire; Tk interactions tested through mocks, not visual Windows validation. Current-head Windows CI remains required. No version change or release publication.
