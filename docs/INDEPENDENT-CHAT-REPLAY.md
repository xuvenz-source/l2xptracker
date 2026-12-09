# Independently reviewed chat replay

The existing replay tool checks preservation of previous accepted events,
not whether the previous recognition was correct. Optional independent
labels allow visual reviewers to evaluate the candidate's actual credited
semantics separately. This works with the original OCR ZIP or full
diagnostic bundle (both contain the chat manifest and rows).

Prepare a local JSON file:

```json
{"schema":1,"sha256":"<SHA-256 of exact ZIP bytes>","labels":{
  "row-01":{"state":"reward","event":["adena","You","Adena",128,0]},
  "row-02":{"state":"reward","event":["xp","You","XP / SP",559,25]},
  "row-03":{"state":"non_reward","event":null},
  "row-04":{"state":"unreadable","event":null},
  "row-05":null
}}
```

These are illustrative labels, not observations. Manually transcribe the
raw pixels, never copy previous OCR output as ground truth. Use exact item
and actor names, full amounts, and zero SP for non-XP events. Omit or leave
null any unreviewed row. If a reward cannot be independently transcribed
in full, use unreadable rather than inventing digits.

Run `python replay_diagnostic_zip.py evidence.zip --tahoma on --labels reviewed.json`.
The report separates prior-output preservation from independently correct,
partial-correct, wrong, false, withheld, multiple, unreadable and
replay-unavailable outcomes. No names or reward values are added to output.
The existing --strict switch remains a prior-credit preservation check,
not an independent correctness gate. No automatic corpus training or
live recognition changes are made.

## 0.63.53 reviewed cohort

`tests/fixtures/reviewed_chat_06353_1235.json` contains the 24 visually
reviewed personal reward/action labels from the 20261208T123538504211Z
bundle, including the 5 withheld rows. The exact archive SHA-256 binds
these labels to the original user-held ZIP; no screenshots, OCR votes,
full diagnostic archive, character identifiers, or backgrounds are
committed. Soulshot labels use canonical activation semantics, not
units consumed. These are selected retained examples, not a measured
session accuracy rate or a training corpus. Replay requires the original
archive; results on the candidate have not yet been observed.

The optional `--require-reviewed-safety` flag requires `--labels` and a
complete reviewed cohort. Incorrect, false, multiple or unparseable
credits, credits on unreadable rows, missing labels and unavailable
replays fail the gate. Correct partial credits and abstentions are allowed,
so a passing safety gate is not a recall or overall accuracy guarantee.
Combine with `--strict` to also preserve previously accepted credits.

The 0.63.53 green foreground audit in Windows CI run 48072336302 found
both disputed Charcoal item names strictly verified. Their shared context
word `have` had independently verified low/high spellings but no common
paired segmentation. The third Charcoal sample also had a `have` failure
(a low-threshold `v` review gap). Blue Diamond Necklace Gem had additional
low-threshold `B` and `G` review gaps. These are review leads, not new
glyph labels. No context word is exempted from verification and no
special-case item recovery is authorized. A regression test records the
specific two disputed rows' current blocker; revise the expectation only
when a validated decoder change resolves it.

## Raw-row native audit (0.63.55 development)

`python reviewed_native_audit.py ORIGINAL.zip --labels REVIEWED.json`
compares native, strict-large and paired numeric candidates, isolated
numeric tokens, and pooled/strict item and consumable candidates against
archive-bound independent labels. Unlike exact OCR replay it reads only
the manifest and raw RGB rows; missing prepared OCR images are irrelevant.
It explicitly excludes wrapped and non-personal rows and reports unavailable
raw images. Expected values select the comparison profile, never a glyph
segmentation or candidate. The output contains row identifiers, fixed
outcome categories and geometry reasons, not actual text or rewards.
Do not use this report as a live acceptance gate or a session accuracy
estimate. Both exact prepared-input replay and independent safety checks
remain necessary when changing credit policy.

### 0.63.54 selected foreground results

Windows CI 48109749746 passed all 2038 tests (two skipped). In the
selected exact-threshold reconstruction, strict paired recognition decoded
183, 83 and 78 Adena; the context-only experiment additionally decoded
248. The 81 Adena row still fails the word-boundary gate. Both correctly
recognised amounts and unresolved rows are now pinned as regression
expectations. Four withheld D-grade rows abstained: three at the
`Soulshot:` token and one at the grade token. The accepted blue control
strictly verified. Animal Bone recovered under the prefix-only experiment;
Animal Skin and Necklace of Devotion Chain remained name-token failures.
Two earlier Charcoal rows also recovered offline. This is a selected
reconstruction, not independent session accuracy or actual end-to-end
reward crediting. No proposed context decoder is authorized in the live
pipeline. The added word-boundary audit describes deltas without aligning
or repairing either threshold. Structural negatives are synthetic and
separate from captured observations.

## Evidence-gated live comparisons (0.63.55 development)

On the existing experimental evidence path only, an uncertain personal
singular green item with a pooled candidate and no strict verification is
compared with the context-prefix reader. It reports pooled agreement,
disagreement or abstention with fixed reasons, not independent accuracy.
An uncertain calibrated blue consumable with no pooled candidate receives
a strict token audit, with fixed layout and token-position reason counts.
Both run after credit/review decisions; neither supplies a result to the
tracker or requests OCR. Timers separately measure their overhead.
No comparison is added on the ordinary non-evidence path. Historical
replay imports are kept outside the small shared contextual reader.

## Candidate transition summary (0.63.55 development)

The raw-row native audit now includes an additive `comparison_summary`
with per-kind reader counts and same-row baseline/alternate transitions.
Numeric comparisons use paired versus context-alternate; green items use
strict versus context-alternate; consumables use strict versus paired-line.
Each reader records correct, wrong, abstained and unavailable counts.
The paired transition counts distinguish abstained-to-correct recovery
from wrong-to-correct correction, and correct-to-wrong or
correct-to-abstained regression. Missing images and missing reader
results remain unavailable, never abstentions. The comparable denominator
excludes pairs with either result unavailable; the total includes all
personal labelled rows selected for comparison, even unavailable ones.
Wrapped, non-personal and unlabelled rows remain in the original row
status counts, not candidate denominators. No new report keys depend on
recognized text or reward values. These are selected evidence comparisons,
not a live credit gate or a session accuracy estimate.

## Threshold-specific word failure localization

The offline native audit now describes each failed paired token for
aligned green item and blue consumable rows. Strict successes require no
additional search. Each failed token reports its position, prefix/body
role and original paired reason, plus independent exact spelling status
at each threshold (missing, unique or ambiguous). Two unique spellings
are compared for agreement or conflict, without reporting either spelling.
Missing or ambiguous spellings are not comparable. Structural failures
remain structural failures; mismatched word bounds are never realigned.
An unavailable aligned layout is represented by null rather than an
empty failure list. This distinguishes incomplete threshold-specific
coverage from different valid segmentation paths, without selecting a
candidate, adding glyphs, or altering the live decoder. The independent
search uses the existing exact word grammar of up to three blank columns;
numeric reward slots are not part of this audit. The selected 0.63.54
foreground fixtures and synthetic index controls exercise these paths.

## 0.63.54 final 17:16 evidence cohort

The two 17:16 archives have distinct SHA-256 identities but identical 27
chat manifest samples and raw row images. The separate archive-bound
label files in tests/fixtures share the same 27 visually reviewed
semantic labels; use only one archive for cohort totals. Six withheld
cash rows total 490 Adena (89, 81, 82, 80, 78, 80); one withheld yellow
Red Cross Badge message is an item, not currency. The 20 accepted rows'
recorded reward semantics match the visual transcription. These retained
rows are not a random sample or whole-session accuracy estimate.

The native audit now evaluates green and yellow item candidates in
parallel, with separate yellow_pooled, yellow_strict and
yellow_context_alternate reader counts and a yellow_profile detail block.
No expected item name or successful candidate selects a colour profile.
The existing green comparison and transition summary remain intact.
Consumable summaries use the canonical semantic label kind "consumable"
rather than the internal colour shorthand "shot".

Twelve selected yellow rows retain exact packed 180/195 foregrounds:
six withheld cash rows, two accepted cash controls and four badge rows.
Their synthetic RGB reconstruction is valid at those two thresholds
only; do not treat it as full RGB or exact prepared OCR replay. Regression
tests report the strict and context-alternate cash results and yellow
item diagnostics without training or authorizing additional credits.

## Numeric-threshold and vital geometry follow-up

The Windows test workflow for the 34-commit candidate (48117543905)
passed 2056 tests with two skips. On the reconstructed 180/195
foregrounds, the paired and contextual numeric readers both correctly
read withheld Adena rows 02 (81) and 05 (78), and both accepted controls
16 and 25. Rows 01, 03, 04 and 06 abstain on numeric segmentation.
The two correct withheld comparisons total 159 Adena; they are not
end-to-end credits or a live recovery measurement. Yellow item
comparisons abstain on strict name verification in all four badge
fixtures; the pooled reader reads rows 13 and 15 correctly.

The independent numeric threshold audit uses each original unique
layout and exact profile index, with the same four-column numeric gap
allowance already used by the paired reader. Ordinary word search
retains its three-column default. Numeric reference labels score
the result only. Missing, ambiguous and nonnumeric outputs remain
distinct from correct/wrong readings. Equal independently decoded
spellings with different boundaries do not qualify as paired
verification. No candidate value is returned by this audit.

The 17:16 bundle retained 8 HP and 8 MP fill-mismatch observations,
4 missing-fill observations per bar and 9 success controls. Recorded
paired endpoint estimates are compatible with the recorded numeric
claims in 4/8 HP mismatches, 7/8 MP mismatches, 0/4 missing HP,
4/4 missing MP and 9/9 controls. These are observation counts, not
deduplicated or independently verified truth. Three HP observations
share detached-tail geometry; the first anchored segment stops at
116/155 and the last at 145/155. Trimming the tail would still not
match the recorded 531/663 claim, so it is not a recovery rule.
The 612/663 claim is also inconsistent with the measured 116/155
endpoint. The MP disagreement example ends at columns 101 and 97
under the existing respective threshold quorums. None of these
comparisons relax the estimator or numeric compatibility gate.

Seven exact fill/digit mask examples preserve the key failure modes
and two controls. The packed payload is SHA-256 bound. Segment audit
reports occupied groups at the original gap limit and first-segment
residual to the recorded claim; no trimmed candidate is emitted.
The live fixed-profile fill reader now defers allocating the moderate
mask if the production anchor is already weak or split. Fixed
thresholds guarantee nesting; the public arbitrary-mask validator
continues to check nesting explicitly. Evidence export still produces
all requested masks. No new endpoint or reward authority is added.

## Isolated yellow glyph overlay experiments

The 43-commit candidate's Windows workflow 48119446800 ran 2067
tests, two skipped, with three failures in endpoint call-count
instrumentation. The optimized path bypassed the previously mocked
public arbitrary-mask validator. The fixed-profile path now has one
explicit computation entry point and the existing cache-sharing tests
instrument that path without dropping any call-count assertions.
Corrected 46-commit head c1cad29 passed Windows CI48120540568.

The independent numeric audit showed all four remaining withheld
cash rows (89, 82, 80, 80) have matching original word bounds,
a correct unique high-threshold spelling and a missing low-threshold
spelling. No numeric conflict was observed in those four rows.
numeric_glyph_overlay.py proposes exact isolated nine-row lower
threshold digit shapes only when the same intact upper shape has
the unique independently reviewed label. Both masks must have the
same separated digit intervals; existing conflicting labels veto the
observation, and competing new labels are quarantined. Only the
180-threshold nine-row index copy is extended, and only the numeric
slot may use it. Explicit index providers avoid global cache changes.
The 4 unresolved rows are training; 14 other retained cash rows
are comparisons, not additional training. Leave-one-row-out and
older reward fixtures add further checks, but repeated character
shapes or session backgrounds may overlap. Ten additional held cash
rows retain exact 180/195 foregrounds (packed payload SHA-256
f40e1b3cb7a458eaa8856c7233f27818da1d42e4a93b8b26e45785e294c2c176).

yellow_name_overlay.py separately evaluates exact manually reviewed
12-row character intervals for yellow Red/Cross/Badge and Blue.
The r in Cross has an interior blank column; never split it merely
because the column is blank. Black's first word has differing
internal threshold bounds and is not annotated in this experiment.
The two Red rows form the first training set; Blue and Black are
comparison rows for that set, with their shared word shapes potentially
overlapping. An expanded all-annotated training replay is reported
separately. Require full word ink coverage, original shared bounds,
single-character labels and no existing or proposed shape conflict.
No context or dictionary may select a name spelling. The optional
context experiment applies only to the original acquisition prefix.
All original indexes remain immutable. Neither experiment adds a
live glyph, changes reward accounting, or establishes independently
measured gameplay recovery. New combined tests are required before
promoting any observed shape to a prospective live policy.

## Reviewed yellow shape shadow follow-up

Windows workflow 48121449838 on 52-commit head 99444b6 passed 2074
tests with two skips. Four isolated lower-threshold nine-row digit
shapes (0 twice, 8, 9) recover all four training rows 01, 03, 04, 06;
the original paired reader already recovered 02 and 05. All six
withheld cash rows now have correct candidates in training replay
(490 Adena), but all four leave-one-row-out trials still abstain.
The fourteen other retained cash rows preserve their original results.
The ten extra accepted cash comparison rows have seven correct
paired candidates and three abstentions before and after the overlay.
This is not a live recovery rate or independent generalization result.

The full manually annotated name experiment adds sixteen
threshold-specific single-character records and recovers rows 07,
12 and 13 with the context-only prefix comparison; row 15 remains
unreadable. Red-only training does not recover either held colour
row. Neither new corpus is eligible for ordinary reward authority.

The fixed reviewed_yellow_shadow module contains only the proven
training records and immutable copies of affected baseline indexes.
It is not a runtime training module. Numeric additions are limited
to the nine-row yellow 180 threshold and numeric slots; name additions
are limited to twelve-row yellow name slots at 180/195. Conflicts
in a later baseline corpus never get overwritten. Context-only
comparison uses the original acquisition prefix index. The offline
numeric training gate additionally rejects complete upper-token
spelling ambiguity even when individual isolated glyphs are unique.

The experimental diagnostics invoke the digit shadow only after a
strict number_no_common_segmentation result, reusing cached geometry.
The name shadow runs after the final accounting decision only on
evidence-enabled exact yellow acquisitions, when the existing strict
item result is unavailable and the row is an uncertain item or accepted
personal singular item. Reuse the existing item layout or cached reward
masks. Both paths count fixed agree/disagree/unconfirmed/abstain/error
outcomes; they do not expose candidate values as event results and do
not invoke OCR. Existing recognition, validation, quantity and event
rules remain unchanged. Extra comparison time is measured separately.
No claim of net runtime improvement or independent recognition accuracy
is made until a new recording and combined CI are available.

## Blue/green reviewed character follow-up and index consolidation

Windows CI48122825694 on 63-commit head 80fb0a8 passed 2083 tests
with two skips. Intermediate CI48124018401 passed 2086 tests with
two skips on head e945651. The SHA-bound 1529/1555 foreground
fixtures were reopened, including individual occupied columns at
both thresholds. Partial manual annotations permit only complete
character intervals with intact shared edges and blank neighbouring
columns. Touching o/t in Soulshot, differing v bounds in Devotion,
and other touching groups were omitted, not guessed. Later added
gates reject misplaced word-edge labels and skipped absent glyphs.

The six training rows provide 82 annotated character observations.
Five new exact threshold-specific shapes, no conflicting observations:
blue 230 S (row 02), blue 250 G (row 04), blue 250 s (rows 05/06),
green 230 and 250 S (Animal Skin row 08). Strict blue replay now
reads all four withheld training rows plus the previous control row
09. Green context-only prefix plus exact names recovers Animal Skin
and preserves the Animal Bone control. Necklace of Devotion Chain
still abstains. Leave-one-row-out blue rows 05 and 06 recover; all
other withheld rows still abstain. Shared recording background and
repeated glyph shapes are not independent gameplay validation.

reviewed_colour_shadow retains these five fixed records in isolated
nine-row blue and green indexes; no runtime learning. The existing
blue evidence review schedules a comparison only on unresolved
strict token segmentation with no ambiguity or structural failure.
The existing green context shadow retries only name_no_common_segmentation
and compares with the nonauthorizing pooled candidate. Both reuse
existing layout and are evidence-gated, separately timed, with fixed
unconfirmed or pooled agreement counters. No event/OCR authority
or changes to the original pooled and paired indexes.

immutable_glyph_index consolidates frozen experimental indexes.
Equal label sets share a single immutable object within each index;
the source and additions are not retained as mutable buckets. It
preserves insertion order, all base labels and ambiguity sets.
Historical expansion uses union of conflicting labels; reviewed
variants preserve an existing key instead. Tests compare the
entire old historical expansion index to the new one for all eight
profile/threshold/height combinations and count label object
deduplication across experimental indexes. This is a structural
memory improvement, not a measured working-set or runtime reduction.

Independent labelled raw-row audit also scores the fixed reviewed
yellow readers and reports same-row transitions from strict Adena
and contextual yellow-name baselines, reusing exact geometry.
Unavailable rows stay separate from abstentions. These offline
comparisons are not limited to rows scheduled for live shadow work.
The original training rows must not be counted as independent
validation. Latest combined CI is required before release.

## Corrected index CI, resource telemetry, HUD totals and target evidence

CI48124986704 on 78-commit head d262a94 ran 2097 tests, with
four errors from an uninitialized yellow name additions map and
one green offline/fixed shadow failure-reason mismatch. Corrected
80-commit head 6808e18 passed CI48125634460 (2097 tests, two skips).
The immutable index regression counted 1000 shape records across
11 indexes, with 410 distinct label objects instead of 1000 separate
objects: 590 duplicates avoided. This is a label-object count, not
a measured working-set reduction.

The four reviewed yellow digit/name, green name and blue comparison
timing names were absent from PerformanceStats.NAMES, so their
timings were silently discarded. All four are now registered.
Tests exercise the actual comparison entry points and resource spike
operation deltas. The corrected telemetry is necessary before
assessing the runtime cost of the added comparison readers.

Main HUD session totals use a separate lazily cached per-tick gross
integer mapping, shared with full farming metrics when necessary.
The totals-only main panel bypasses Decimal rate calculations and
supplemental widget/forecast callbacks. Existing metric update
cadence, focus guards, positioning, formatting and accounting remain
unchanged. No live CPU reduction is claimed.

Target evidence preparation (owned frame bytes and exact digests)
is performed outside PauseGate.lock. Final publication retains the
original pause/revision/rebind/halt checks under the lock, and stale
prepared samples do not consume sequence IDs. Tests cover transitions
during preparation and invalid frames. No capture worker is added
and no target identity or kill attribution is enabled. Target replay
accepts an optional schema-1 SHA-256 label document bound to the exact
outer or standalone archive. Legacy unbound label maps remain
supported and explicitly marked. Validate the entire label map
before invoking the reader. Report identical/distinct/unavailable
threshold input masks separately by independently labelled state,
without changing two-vote acceptance or scoring. This is offline
replay only; prospective target calibration remains outstanding.

## Vital current-crop cache and row extent research

CI48126576817 passed on 90-commit head 0bf301d (2106 tests,
two skips). FillTrackReader now lazily serializes one exact full
bar identity per immutable frame; the production and endpoint caches
share it. Endpoint cache lookup checks its own current crop identity,
rather than relying on a preceding production fraction call. Reuse
the retained production key object only when it equals that identity.
Retain the existing bounded byte limit and clear-on-invalidation
behavior; no fraction or recognition rule changes.

The profile mask builds one owned boolean buffer and applies the
remaining conjunctions in place. No shared colour channel, other
mask, or original RGB crop is mutated. A local NumPy kernel check
used 128 random RGB-derived HP channel sets at each size, nine
alternating batches of 20 repeats; exact mask equality verified.
Median milliseconds per 2560 masks, old -> new: 10x155 12.214 ->
11.830; 12x155 13.298 -> 12.917; 26x512 33.749 -> 33.239.
These are local microbenchmarks, not Windows monitor CPU measurements.
A masked where= implementation was substantially slower and not used.

Reopened the 1716 raw diagnostic bundle, all 33 retained vital
observations. Row extent audit reports each row anchored by at
least four of the leftmost eight columns; first segment ends before
the first gap larger than bar height, with final ink extent reported
separately. No numeric pair is consulted to choose a row or endpoint.
For four missing HP observations the production mask has no anchored
rows; moderate has three rows ending at column 9; relaxed has three
rows ending at 41/41/44/45 respectively and two ending at 9.
This is useful localization, not two-threshold confirmation.
All four HP success controls contain relaxed-profile anchored-row
extents reaching column 152 of 155. Detached-tail native HP cases
have eight moderate rows ending at 116, one at 14, one at 9;
the recorded digit ratios remain inconsistent with simply trimming
to 116. Missing MP rows have six production rows ending at
27/29/29/28 and two at 9. The existing endpoint policy already
identifies those MP endpoints. Recorded native digit claims are not
independent numerical truth. Do not promote a weaker colour rule.
Tests pin the distributions on the retained exact masks and include
synthetic detached-tail, buffer ownership, changed-crop cache, and
cache bound cases. New combined CI pending.

## First independent 0.63.55 evidence (0415 UTC, Dec 9)

Archive SHA-256: 4b8e2e189ecc3b9f198780bacc53d7c7001743faf13ba2f0bd9e58494cb64947.
Manually reviewed all 25 retained raw rows. Nineteen accepted events
match visual semantics; one partial XP row records 17 SP but withholds
350 XP; five reviews withhold Blue Cross Badge twice, Black Cross Badge,
D-grade Soulshot activation, and 78 Adena. The next 350 XP/17 SP capture
was accepted. These are retained observations, not session accuracy.
New independent labels cover all 25 rows; exact paired foreground fixture
covers rows 1–6, 7, 8, 10–13, 18 (18044 packed bytes, SHA-256
22b2aa249045336464e4c035120b9bc22dd22d3f073a46645449a81a5fe87052).
No background pixels or original prepared OCR inputs are preserved in
this fixture. It is not used to train or authorize a glyph. The fixed
blue and green shadows now have independent raw-row audit scores and
same-row transitions alongside the existing yellow readers. Fresh
paired replay outcomes require CI; do not assume recovery.

Lifetime recognition outcomes: 40 small, 16 native, 37 OCR, five
review, one partial; 43 fallback rows, 103 chat OCR calls, no
dropped/unread rows. Vital first monitor outputs: 6318 captures,
HP 6247 native + 22 native endpoint, MP 5783 native + 468 endpoint.
13 completed vital fallback attempts, none verified; 56 OCR calls,
nine last alternates skipped by the unwinnable-consensus rule.
All 13 first luminance passes and all four executed second luminance
passes unparseable; four single-compatible votes on neutral100.
Do not weaken voting or fill verification. 2009 of 2010 covered
capture rejections were preflight skips.

Resource report: 17709 samples over 9678.234 seconds, 2.67% of one
logical core average (tracking 7.78%, idle .68%, paused 4.92%),
45 spikes, 13 delayed samples, longest 8110 ms; no >=16 MiB jumps.
Working set 68.38 to 112.68 MiB, peak 115.14 MiB. GDI 85->97,
USER 541->606. No leak or controlled before/after conclusion.
Reviewed shadow timing names now visible (yellow name 21 calls,
blue one; no yellow digit or green name calls). Target evidence
setup not_requested, retained zero, no target archive. Corrected
outdated calibration copy and added on-demand target status, a
shortcut to Advanced and more precise empty-export guidance.
The checkbox is still explicit, defaults off on application launch,
and applies to the next session; settings rebuild preserves it.
No additional capture worker, recognition authority or automatic
target accounting introduced. Published 0.63.55 unchanged.

## Unified diagnostic lifecycle and verified fresh replay

The 19-commit unified diagnostic checkpoint b4a6075 passed Windows
CI48238347638 (2132 tests run, two skipped, zero failures).
Automatic stop-bundle failure is now explicit retained-evidence state:
starting another session or closing requires confirmation to discard it.
A manual All retained export clears the failure only on successful
completion for the same stopped collection and run ID. A recent export
does not clear it. A new session cannot start during diagnostic export.
Existing history save and reset/close failure protections remain.
Full bundles report distinct retained HP/MP history, missing-fill and
success-control counts, without counting the duplicated latest views.

The 9-commit checkpoint CI48236139036 (2124 tests run, two skipped)
confirmed fresh 0415 paired replay. The unchanged comparison readers
recover already-accepted XP rows 7 and 10 with context-only alternate
decoding, and the fixed yellow name reader recovers the accepted Blue
Cross Badge row 12. Accepted D-grade shot row 8 remains correct.
All six partial/withheld observations remain abstentions: row 1
edge_pixels; yellow badge rows 2–4 layout; blue shot row 5
no_common_segmentation; 78 Adena row 6 context_no_common_segmentation.
The green Silver Nugget row 11, Black Cross Badge row 13 and cash
row 18 still abstain. These are exact paired-mask replay results,
not fresh full RGB OCR or proof of overall accuracy. Results now
have explicit regression assertions. Added offline edge occupancy
audit for numeric edge vetoes, comparing both original thresholds
without removing pixels, padding or relaxing the acceptance policy.
No target captures were present in 0415; target OCR/attribution is
still not enabled. New combined CI pending. No release.

## Shared clipped-row failure and lattice observability

The 26-commit head 946c1dc passed Windows CI48239527765
(2139 tests run, two skips, zero failures). Reopened the exact raw
0415 archive and independently measured both configured native
foreground masks of all four initial 14-pixel rows. Row 1 XP has
11 occupied rows, y=3..13, one bottom-edge pixel at both thresholds.
Yellow badge rows 2, 3, 4 likewise have height 11 at both thresholds
and bottom-edge counts (2,1), (2,2), (2,2). Later 17-pixel controls
10, 12, 13 have intact height 12, y=4..15 and no edge pixels.
Their corresponding horizontal word extents agree exactly with the
earlier clipped observations. The four unresolved rows were retained
at approximately 03:31–03:33 UTC; later retained examples use
17-pixel rows. The archive specifies configured pitch 16, latest
queued frame alignment [17,14,true], but that frame is explicitly
not the source context for the earlier rows. Do not infer the earlier
lattice phase or exact cause of the short crop from those observations.
Four of the six partial/withheld observations have this shared clipping
symptom; not a population failure rate.

Strict item geometry now exposes fixed failure reasons (edge_pixels,
glyph_height, threshold_geometry, word_bounds, word_spacing) without
altering acceptance or lazy mask generation. Offline audit describes
both thresholds' original extents and gap widths, no repair or names.
Tests pin all three clipped badge pairs against intact later controls.
Added opted-in, bounded chat alignment transitions: after the capture
revision is accepted, record periodic measured and adopted lattice,
configured pitch, clipping flag and crop dimensions. Consecutive
identical observations share one entry, retain latest 64 transitions
plus total observation count. No extra capture, OCR, or full-frame
retention. Full recognition report only; recent snapshots retain their
existing window semantics. Not row-level provenance; no attempt to
repair clipping or weaken edge gates. New combined CI pending.

## Capture-batch provenance and context lattice audit

The 35-commit checkpoint 79bd1a0 passed Windows CI48248032381
(2143 tests run, two skips, no failures). Subsequent diagnostic jobs
carry optional immutable capture-time geometry: captured timestamp,
configured pitch, adopted pitch/phase/confidence, clipping flag and
source dimensions. The bounded Sweeper lookahead preserves the
original prefix context on flush, and both source contexts when
joining two physical rows. Ordinary jobs with diagnostics off retain
the original two-field shape. Worker adapters attach validated batch
geometry to retained samples; this is job-level provenance, not an
assertion of a sample's exact index in a multi-row batch. Legacy replay
and unread queue accounting remain compatible. No additional screenshot,
OCR pass or acceptance decision is introduced.

Offline chat_alignment_audit.py compares fixed calibrated foreground
counts at explicitly supplied lattice cuts, including adjacent
same-column connections and ink outside complete slots. Run:
python chat_alignment_audit.py <bundle.zip> --lattice 16 14 --lattice 14 3
It reads the bounded latest queued chat context and recorded alignment,
rejects nonstandard reward palettes and emits only geometry/counters
and source SHA-256. This is not a live alignment selector.

Reopened exact 0415 archive SHA 4b8e2e189ecc3b9f198780bacc53d7c7001743faf13ba2f0bd9e58494cb64947.
Latest queued RGB context 113x345, PNG SHA
ab95344b8469382d598dac27a65b3574268b546e0509332401e6264ac43d5248.
Recorded configured pitch16, adopted [17,14,true]. At 17/14 the
complete-slot extent is -3..99 (exclusive), with no internal cut
contacts across all eight fixed foreground profiles. The incomplete
bottom tail contains 438/415 green foreground pixels (230/250); it is
not evidence of a missed credited reward. At illustrative 16/14,
XP cut62 crosses one connected pixel at both thresholds; cash cut78
contacts ink above but no connected crossing. At illustrative 14/3,
XP cut59 crosses26 pixels per threshold; cash cut73 crosses33.
Alternative phases are hypothetical on this later frame, not the
measured earlier short-row lattice. Pinned sparse vertical counts and
adjacent-column intersections, not raw RGB or player names, in fixture
chat_alignment_06355_0415_context.json. No claim of a live clipping fix.

Lattice fitting now reuses exact pairwise centre offsets across candidate
pitches, avoiding repeated subtraction; floating arithmetic order and
tie-breaking unchanged. Reference parity covers 468 deterministic
sparse/jittered/noisy centre sets. No measured Windows CPU improvement.
Combined new CI pending; 0.63.55 published remains unchanged.

## Exact numeric composition and target archive efficiency

The 48-commit checkpoint 5614a27 passed Windows CI48252134870
(2152 tests run, two skips, zero failures). New offline yellow
numeric comparison composes the existing reviewed numeric index
with the existing independent exact context-only spelling policy.
Numeric positions still use strict common segmentation and the
four-column maximum gap; context slots use three. Existing live
shadow calls retain the original default policy. Four-policy
same-row summary preserves paired, context alternate, reviewed
digit and combined outcomes, including missing/unavailable readers.
No new shapes trained, no acceptance change. Real historical cash
controls and fresh 0415 cash samples are compared by regression
tests; results of the new composition require CI.

Numeric reward audits now report every failed token's role and
independent threshold coverage, without emitting any decoded word
or amount. Numeric alternate results must exactly match the strict
token result. The existing geometry vetoes remain unchanged.
Optional capture-batch metadata gets an independent consistency
classification (legacy unavailable, consistent, partial,
inconsistent, invalid), checking original source dimensions,
physical row counts and adopted pitch against the recorded crop.
A consistent batch is not exact per-row provenance or proof of
complete text. The batch bottom_clipped flag is the last periodic
clipping observation, not a fresh per-row completeness decision.
Metadata status does not change native audit recognition scores.

Target evidence validates frame-local name geometry through a
private synchronous view, while public name_crop still returns
owned pixels. Avoid a separate name array copy before hashing;
retained raw frame bytes and exact name identity are unchanged.
Target PNG members are stored rather than compressed a second time;
legacy deflated PNG archives remain readable. Replay checks the
16 MiB standalone / 128 MiB outer archive limits before opening
or computing the archive digest, and rejects duplicate outer
members before decoding the embedded ZIP. Existing target schema,
crop bounds and sampling rate unchanged. No new live target OCR
or attribution. These are code-path savings, not measured live
Windows CPU reductions. Latest combined CI pending.

## 0.63.55 09:02 UTC evidence: first real target cohort

61-commit checkpoint 6f7b0b8 passed Windows CI48267626096
(2162 tests run, two skipped, zero failures). The combined yellow
numeric/context comparison remains an abstention on both fresh 0415
cash rows; row6 fails context position0 at both thresholds, row18
fails context position1 at the lower threshold. No promotion.

Reviewed both submitted 09:02 archives (full SHA
b83dae122414c4d13663222c60b8fb293d8ba45c9554d58bc316e6dc5b2c50c6;
OCR SHA 53a2fade39f1704810ea2c16fa00961d355e65fd17a56b77b4e4a670a015b032).
Both pass ZIP integrity, contain the same 13 raw chat PNGs. Independent
visual labels: XP/SP 701/34 (partial), 872/44, 701/34, 598/28, 850/43;
Black Cross Badge x1; Adena 180,217,264,203,204,163,151 (1382 total).
Twelve recorded full outcomes agree with visible semantics; row1
XP701 accepted with SP unknown, visible SP34. Original OCR pass
strings disagree (34/24/74), no majority-vote promotion. Both rows1/3
show the same amount with 12 ink rows at both thresholds, no edge
contact. Row1 18px vs row3 19px crop, not the earlier 14px clipping
symptom. Full manifest latest alignment [19,14,true], not earlier
row provenance. Added exact 235/245 and 180/195 paired foreground
fixture for 13 rows, mask SHA
524df02feff034c091c6d3de50121f5ce1a75bea12955e5ff8f5345341046d73,
and archive-bound labels for both archives. Fresh candidate replay
pending CI; no new training.

First retained live target evidence: embedded SHA
e55ea48aedbab74c9fcbb68affe5a0859a5445e8a63c17b81f34364217ea018b.
98 attempted / 98 accepted / zero rejections or errors, 32 retained,
66 dropped, 26 unique exact name crops, 5 duplicate evictions.
All frame hashes verified; frames 160x45, name region x19,y4,w125,h18.
Manual labels: IDs71–81 selected Ol Mahum Captain (11 repeated
observations of one name), IDs63–70,82–86,91–97 no selected target
visible (20), ID98 obscured by text overlay (unreadable). Both
luminance thresholds160/190 yield empty masks on all 20 negatives,
edge contact on overlay, intact distinct masks on all 11 positives
(name extent y6..15,x9..103 relative to name crop). Red row27
foreground count (R>95, R-G>45,R-B>45) for 71–81:
150,133,125,98,80,54,28,1,0,0,0. This is descriptive occupancy,
not calibrated HP or proof of kill; selected name persists after
red fill vanishes. Bound independent labels and exact paired
name masks (18048 packed bytes, SHA
5ea9c895b858ad4954c1670254deaef9a7eb654c853289a2ff647f6165db3d1a).
Expose fixed first-failure mask geometry reason without changing
gate; target replay reports geometry separately from OCR results.
Regression mocks test no OCR on negatives and two distinct OCR
inputs on positives; not actual Tesseract accuracy. Target names
remain comparison-only, no attribution or automated kill counting.

Resource standalone report: 49599 samples over 26843.812 seconds,
134 spikes, 5.49% one core average (0.172% aggregate 32 logical
cores); tracking9.67, paused5.75, idle0.68% core; peak54.27% core
(1.70% aggregate) in idle. 16 delayed samples, max8110ms idle with
zero measured CPU; no >16MiB RAM jumps, working set68.38→121.59MiB
peak129.60MiB, GDI85→97 peak113, USER541→603 peak634. Not proof of
leak or UI freeze. Bundle resource snapshot is 46 samples later
(49645,135 spikes), not an independent recording. Lifetime top
thread CPU ms: ui_tick208906, hud_update107547, dashboard_refresh91828,
vital_capture46281, player_status_worker41750, globe_render31438,
chat_row_masks22359; overlapping timers not additive. Target poll
1173 calls, total1562.5ms thread CPU, p50 wall5.732ms, p95 11.539ms,
lifetime multiple collections. Chat mask reuse17985/75769 (23.7%),
zero dropped/unread queue rows.

Vital accepted14837 frames, HP first native13994 + endpoint98 +
OCR cache1; MP native13384 + endpoint716. Endpoint recovery now
substantial for MP. 18 completed fallback attempts, 77 OCR calls,
11 unwinnable final alternate calls skipped; one verified standard
consensus, 6 single compatible and 11 insufficient votes, no relaxed
authority. 29 retained observations (HP4/MP8 native misses, 4 each
missing fill, HP4/MP5 controls). Native misses all have matching
numeric pairs across thresholds and endpoint candidates. Eight
missing-fill rows around 07:20:28–29 UTC all lack a parseable numeric
pair, unlike earlier dark-HP claims. MP all three profiles empty in
all four; HP endpoint weak_anchor, weak_anchor, detached_tail,
split_anchor. No basis to lower colour thresholds or infer zero
HP/MP from missing fill. Covered/window-unavailable 46653 capture
results (46647 preflight skips). Need prospective evidence to
distinguish capture unavailability from real empty bars. No release.

## First target-only glyph index and 0902 context investigation

71-commit checkpoint 8b9515e passed Windows CI48269124062
(2169 tests run, two skipped, zero failures). On the original
0902 partial 701 XP / 34 SP row, both strict paired numeric slots
are correct; independent numeric thresholds agree. The contextual
words at positions 1 and 4 ('have', 'XP') have lower-threshold
missing coverage and unique upper spellings. The later row3 of
the same reward has an exact context-alternate candidate. All
four other 0902 XP rows are correct in the existing alternate
comparison, seven Adena rows correct in strict paired and reviewed
digit readers, Black Cross Badge comparison still abstains.
These are offline candidates, not verified live credit policy.

Reopened original 0902 raw PNGs. Proposed three explicitly reviewed
isolated lower XP context shapes: v in have (width6,
00085049000c000000), X (width5,0454e23951000000) and P (width5,
e423197210800000). Original 12-pixel body, no cut through touching
ink. Exact low-only overlay retains original competing labels;
requires missing original low spelling, unique original upper
spelling and unique equal expanded low spelling. Baseline verified
context reads unchanged; only XP context slots can use it. Both
amounts still require original strict paired numeric slots and
full reward grammar. No live import/authority or numeric training.
Compare the 0902 training row and existing 0415/0902 controls;
combined CI pending.

Target glyph research is separate from chat libraries: observed
white text has 10-pixel body, 3 common word spans (widths9,37,39)
and at least four blank columns between words. The first frame71
contains 12 isolated letter observations representing ten distinct
labels (O,l,M,a,h,u,m,C,i,n). Fixed target-only immutable threshold
indexes store ten exact shapes at each of 160/190. Touching 'pt'
columns79..88 (exclusive) in Captain have upper-threshold boundary
loss; do not invent a split or learn a joined group. Use existing
strict paired search with explicit target thresholds, no chat
index, whole-name witness, or name dictionary. Reopened all
11 positive frames: 3 distinct lower masks, 6 upper masks, 8
distinct pairs. Independent exact comparisons against the frame71
isolated records verify 12/12 isolated positions in frame71,
and 104/120 positions across frames72–81 (temporal controls of
the same enemy). Full native name remains unresolved; no target
presence or absence authority. Native-only replay CLI:
python target_replay.py <bundle.zip> <bound-labels.json> --bundle --native-only
Reports isolated-run coverage, distinct exact pairs and bar
geometry separately from name results, without OCR.

Original target bar masks: frame160x45, exact name region
x19,y4,w125,h18; original rows25..31, R>95, R-G>45, R-B>45.
Packed 4480 bytes across32 samples SHA
2ea0fe26f8134b30a57f4d0413a1373883942e1dca3e136ab19fdfae82e20369.
Frames71–78 show equal contiguous red extents in four body rows
27..30, anchored at x6, widths150,133,125,98,80,54,28,1.
Row26 bevel lies within that extent (or empty in sample78).
Rows25/31 are empty. Frames79–81 have an intact name-like layout
but no red witness. All other21 frames fail name geometry;
no red fill result inferred. Added offline bar audit for precisely
this reviewed crop geometry, rejects detached ink, unequal body
rows, unknown geometry. No HP fraction or kill count emitted.
Native-only replay includes aggregate witness status. No live
sampling or archive schema change. No measured UI speedup:
reviewed dashboard/HUD hot paths but did not change live refresh
cadences on this evidence. Intermediate CI48270365314 failed one
assertion expecting missing instead of boundary on the touching
target run; fixed in 138f835 (actual boundary loss). Remaining
combined CI pending. No publication.

Subsequent CI48270783087 passed at 0429aa5 (2175 tests run, two
skipped, zero failures). Reviewed XP context comparison correctly
recovers 0902 row1 701/34 and preserves all other four 0902 XP
controls plus 0415 rows7/10; 0415 clipped row1 still abstains
edge_pixels. Pinned these exact outcomes in regression tests.
The new target isolated-run and native-only replay tests also
passed at this checkpoint. Later bar geometry tests and final
combined workflow remain pending. No live promotion.


## Per-word target evidence reporting

Native-only target replay now records the exact full-name abstention
reason, per-sample name layout and bar witness status (columns only
when the strict anchored witness is present), and independently
decoded complete word candidates. A failed word does not conceal
evidence about other words; no partial name is returned by the full
reader. Word outcomes compare by position only when the independent
label has the same word count. Unaligned outcomes are not correctness
claims. Expected name diversity and conflicting labels on identical
valid paired masks are reported separately from frame counts and
distinct mask pairs. The 0902 cohort still represents just one
enemy name, not eleven independent identity tests.

Regression checks pin the sample71 expected Ol / Mahum / abstained
Captain word results, unchanged full-name abstention and non-target
geometry rejection, and verify a conflicting-label duplicate is
counted once as a distinct pair. No additional training, fuzzy
repair, presence/HP inference, live OCR changes or kill authority.
These new assertions require confirmation by combined CI.


## Target retention and same-recording glyph expansion

Previous 92-commit checkpoint 67875b0 passed Windows CI48272195641.
The opt-in target evidence sampler now prefers repeated exact whole
frames over different full frames with the same name crop, while
preserving the existing name-diversity priority, recent reserve,
32-frame/8MiB limits and two-second cadence. It reuses the manifest
RGB hash; no additional screenshot, OCR, or archive schema change.
Report unique frame variants and exact frame duplicate evictions
separately from unique name crops. Raw frame differences may reflect
any visual change, not necessarily target health.

Verified retained packed mask digest
5ea9c895b858ad4954c1670254deaef9a7eb654c853289a2ff647f6165db3d1a.
Reopened paired foregrounds, including sample72's isolated M at
23:30 and m at 53:60. Both have blank surrounding low-threshold
columns and intact strong edges. M adds one exact lower-threshold
shape; m adds one exact upper-threshold shape. The original
sample71 profile remains fixed. Separate temporal profile retains
all original labels and adds these shapes without fuzzy matching
or conflict override. Comparison uses one validated layout, each
complete word decoded once per profile, with the first failing
word reason unchanged. Native replay reports both profiles.
Expected regression counts from the exact mask inspection:
116 to 131 verified isolated runs across all eleven target
frames; 107 of 108 isolated positions on samples73–81, excluding
both training frames. These are same-name temporal controls,
not independent enemy identities. The O upper variant in
sample79 remains unresolved. Expected expanded word results:
21 correct, 12 abstained; all eleven full names still abstain
because the joined pt boundary is not supported. No live promotion.

Added independent linear-scan attribution reference tests on 240
deterministically generated traces plus exact two-second boundary
and duplicate XP-anchor controls. Compare per-event attribution
and conservation of estimated kills, XP, SP, Adena and item
quantities. No change to production attribution rules. These
are synthetic policy tests, not proof of actual enemy deaths.
Latest combined CI is required to confirm the new regression
assertions; no version bump or publication.


## Reviewed target geometry and explicit complete-word training

The 104-commit checkpoint e0f902f passed Windows CI48274340682,
including the 240 synthetic attribution traces, frame retention
changes and the pinned 116-to-131 isolated-run comparison. These
are same-name temporal controls, not general name accuracy.

The trainable research profile previously handled only 9/12px body
heights, whereas the first real target recording uses 10px. It now
accepts 10px only through the existing strict common-bounds,
common-word-spans and spacing gate. Legacy 9/12px handling remains
unchanged. Full-name and partial-word training of the new geometry
require contiguous low-threshold groups and strong edges at both
thresholds, never artificial splits or groups spanning blank columns.

The optional offline label field word_groups maps zero-based word
indices (canonical JSON strings) to explicit [label,start,stop]
groups in tight full-name coordinates. Keep groups empty when using
word_groups. Both formats remain independently source-bound; old
label documents need no migration. Older research tools will reject
the new optional field. Selected words must match the independent
name label, cover all their ink, and pass validation atomically.
Other words contribute no training evidence. Review images show
numbered geometric spans, not predicted spelling. Both glyph-only
and presence-plus-glyph replay tools report partial-word training
separately. This is an offline research workflow, not live learning.

Regression fixtures use the existing sample71 masks: explicitly
reviewed Ol and Mahum teach fourteen threshold-specific shapes;
Captain remains unavailable. Invalid word positions, skipped ink,
combined separated letters and the joined pt strong-boundary loss
must reject the entire training selection. Legacy documents still
load. Both CLI label readers now bound the actual bytes read to
256 KiB and reject duplicate JSON keys at all nesting levels.
Offline bar audit reuses the exact already-validated name layout;
standalone bar results and all 32 retained frame classifications
are pinned for parity. No additional screen capture, live OCR,
health fraction, target timeline or kill attribution authority.
Latest combined CI required before treating the new assertions as
verified. No application version bump or publication.


## Unified diagnostic compatibility and recovery

The 120-commit checkpoint 668e16b passed Windows CI48275971108.
The existing diagnostic cleanup recognizer did not understand the
newer target ZIP and recent HP/MP JSON components, so otherwise
valid generated archives containing them were not eligible for
confirmed cleanup. Recognize those components only when manifest
counts and declared component paths agree, with bounded nested
metadata validation and matching snapshot windows. No PNG decoding
during cleanup, and no claim of pixel authenticity or full ZIP
integrity. The existing confirmation, 30-day cutoff, newest-per-type
protection, identity rechecks and legacy export handling remain.
Archives beyond the conservative 128MiB preflight limit or component
limits, unknown members and malformed metadata are preserved.

Manual full/recent exports use the existing diagnostics folder by
default, with a temporary file creation probe for existing read-only
directories. If the normal folder is inaccessible, the user can
choose an alternate folder before payload preparation. Cancellation
or a lifecycle change during the picker does not start a writer.
Only a successful full retry for the same stopped collection clears
the automatic-save failure flag. Recent exports do not clear it.
This does not guarantee write success after a folder has been chosen
(e.g. a later disk-full or permission change).

The shared strict diagnostic JSON decoder rejects duplicate keys
and explicit non-finite constants in cleanup manifests, target ZIP
manifests and target label files. Regression coverage checks actual
target/vital exports, missing or unexpected components, oversized
archives, malformed metadata, alternate folder recovery and stale
lifecycle state. No live recognition thresholds, target authority,
capture cadence or release version changes. Latest combined CI
required before claiming the new regression cases passed.


## Vital OCR mask-stage consolidation

The 134-commit checkpoint 0059412 passed Windows CI48278671199,
including the new unified diagnostic compatibility and recovery
regressions. The fallback reader now prepares standard neutral-minimum
masks first, and only prepares the alternate luminance family if the
existing three-pass decision needs further votes. For raw/sparse keys
this avoids integer luminance computation and alternate mask packing
on standard consensus or conflict. For packed keys it avoids alternate
unpacking, while retaining exact duplicate-mask reuse within the job.
Both eager comparison and staged production readers share the same
mask family builders and packed-input validation. Standard masks
retain thresholds 115/140/100, spread <=45, scale 6, PSM 7; alternate
masks retain luminance 140/175, spread <=80, scale 8, PSM 8. Existing
whitelist, timeout, preparation image reuse, call order, consensus,
conflict handling, experimental fourth-pass short circuit and input
audit semantics are unchanged. No new cross-capture cache or change
to the independent native/fill decision is authorized.

New bounded performance operations vital_ocr_standard_masks and
vital_ocr_alternate_masks separately measure worker mask preparation,
including packed-key reconstruction, but not Tesseract or PIL resizing.
These timers are nested in vital_ocr and must not be added to its total.
They measure actual preparation calls, not hypothetical OCR calls saved.
The existing resource telemetry schema and outcomes remain additive.

Seven regression methods cover independent integer RGB mask arithmetic,
eager/staged packed byte and prepared image parity, alternate deferral
on standard consensus/conflict, cross-family duplicate unpack reuse,
486 scripted vote paths (243 sequences per short-circuit mode), and
stage timing counters. Synthetic OCR responses test decision policy,
not actual Tesseract accuracy. Latest combined CI pending. No measured
live CPU savings, version bump or experimental publication.
