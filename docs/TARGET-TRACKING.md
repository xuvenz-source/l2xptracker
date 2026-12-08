# Target history and kill tracker: foundation

This is an offline foundation, not a live target recognition release.
Existing recognition, reward accounting, farming cadence and settings
continue unchanged. The target frame screenshot is a design reference,
not evidence that the provisional OCR thresholds work in-game.

## Capture architecture

1. Future setup selects the complete target frame and a tight, padded
   name region within that frame. The crop is client-relative. Calibration
   must be bound to the current game window identity and client size.
2. The future scheduler must use the existing pre/post visibility, focus,
   geometry and capture-revision guards. Never capture a covered window
   or infer an enemy when a frame is unavailable.
3. TargetCaptureWorker accepts one already-validated crop, owns its
   pixels and performs provisional two-threshold name OCR. It rejects
   expired or invalidated results and invalidates in-flight reads when a
   submitted crop changes. The capture owner must interrupt on capture
   failure, manual pause, session rollover, changed calibration and
   lost binding. No polling or Tesseract work occurs until integrated.
4. TargetTimeline requires two distinct, time-ordered agreeing captures.
   It does not backdate confirmation. It extends only to the last
   supported observation, and breaks continuity at an unknown read,
   revision change, interruption or more than 2.5 seconds between
   accepted observations. It does not distinguish no-target from
   unreadable yet. The 2.5s research limit needs live validation.
5. Store versioned target_tracking spans in the existing original-session
   JSON. No database migration. Missing field means old/uninstrumented
   session. A 50,000-span limit stops further attribution explicitly
   instead of silently evicting earlier evidence.

## Kill tracker and attribution

History > Target / kill tracker opens a read-only archive-wide report.
Filters search character, target and attributed item name independently.
Selecting a row shows original sessions and inventory-style item counts.
Double-click a session to locate it in the normal history tree.

The report counts original sessions once even when merged reports overlap.
Confirmed character names group case-insensitively; unidentified or mixed
character sessions remain separate, never assigned to a guessed name.
Old sessions show unattributed personal totals, not retroactive target
recognition. Selecting an enemy is not evidence that it died.

- Personal XP/SP events with at least one known value count as estimated
  kills, consistent with existing session totals. An event strictly
  inside an observed interval has a target association.
- Adena/item events require a single preceding personal XP reward within
  two seconds, inside the same observed interval, and no competing XP
  event within two seconds on either side. Equal timestamps are
  ambiguous. The model uses capture timestamps, not OCR delivery order.
- Everything else remains unattributed. Party loot and consumable use
  are excluded from this personal reward report. Missing XP/SP is not
  invented. No exact-death claims, no new credits and no alterations to
  authoritative session events. These temporal assumptions require
  prospective gameplay validation, especially rapid kills, AoE, delayed
  or manual pickup and changing targets.

## Inventory tile assets

The grid shows item name and complete exact count; small quantity
overlays resemble inventory slots. Neutral placeholders are intentional.

Optional local artwork lives beside settings.json in item-icons/.
Create manifest.json mapping the exact display name to a simple local
PNG filename, for example:

    {"Thread":"thread.png","Blue Diamond Necklace Gem":"necklace-gem.png"}

The names use whitespace/case normalization only. Ambiguous manifest
entries and invalid/missing files fall back to placeholders. Do not
supply unlicensed assets. No network fetching or automatic item-ID
guessing. Images are capped at 256x256 source pixels and 1 MiB file
size, resized to 32x32, and cached in a bounded 128-image LRU. Full
counts remain visible even when the overlay cannot fit the number.

## Gates before enabling live capture

- Add opt-in calibration UI and capture ownership, including focus and
  pause/rollover invalidation. Measure actual OCR worker cost and
  choose a cadence with evidence; do not poll OCR at HUD refresh rate.
- Collect labeled target crops with multiple enemies, name lengths,
  backgrounds, no-target and unreadable states, target switching and
  level/status decorations. Assess the provisional OCR thresholds.
- Collect synchronized target transitions and XP/SP/Adena/loot events
  with known outcomes. Establish false-association and abstention
  rates. In particular, distinguish multiple same-name enemies, parties
  and delayed loot. Do not promote temporal association to exact kills.
- Verify Windows history layout, keyboard navigation, scroll behavior,
  theme rendering, packaging, and legitimate game icon assets.

## Guarded calibration adapter

The optional settings field `target_calibration` (schema 1) holds an explicit
enabled flag, saved title/class/client dimensions, a client-relative frame
rectangle and a frame-relative name rectangle. Invalid or mismatched optional
geometry is discarded without invalidating chat settings. The adapter is not
called by the live scheduler yet. It requires foreground focus, current
window identity, matching geometry, visible desktop bounds and a clear
Z-order region before and after the grab, plus an unchanged session/policy
revision. It returns owned RGB pixels or no evidence; the owner must interrupt
the timeline on failure. The conservative Z-order check may reject some
transparent overlays. No no-target classifier, setup UI or cadence is enabled.

## Capture lifecycle seam

`TargetCaptureLifecycle` is a caller-scheduled, GUI-owned offline adapter.
It composes the guarded capture and single-flight worker, compares each
current name crop before draining an already-running read, and retains the
worker slot across session rollover. It exposes detached optional archive
snapshots only after a guarded capture and bounded aggregate counters.
Pause, invalid capture, calibration/revision change and finish invalidate
pending work. No live timer, capture callback or archive assignment has
been wired into the application. The eventual scheduler must sample often
enough to observe target transitions and supply explicit interruption
notifications between samples; this adapter cannot infer unobserved changes.

## History explainability

Unattributed rows retain a read-only reason breakdown (missing capture,
invalid timestamp, outside interval, no nearby XP/SP, competing XP/SP,
nonpreceding XP/SP, or different interval). The reason counts reconcile
to unattributed reward event counts; association rules are unchanged.
The history table supports numeric column sorting and retains a selected
row across sorting/filter changes when it still matches. Matching-row
totals include all rewards in those rows, not just the matching loot item.

Inventory artwork reloads on explicit history Refresh, including removed
files and edited manifests. Exact duplicate JSON keys and normalized name
collisions are treated as ambiguous even when one entry is invalid. Icons
retain their aspect ratio inside the 32px transparent square; item counts
and display names remain unchanged.

## Target setup in bound-area editor

Settings > Tracking > Calibrate target frame opens the existing frozen
client editor. Select Target frame and draw the full target panel, then
Target name and draw the tight name-only field (include blank padding).
Both preview and native-overlay editors support the fields. Save persists
the geometry only; it does not start OCR. Clearing Target frame clears
both fields. Incomplete/out-of-frame selections cannot be saved. Existing
chat persistence preserves valid target geometry only for the same
title/class/client size. Export target evidence writes the chosen native frame to a replay-compatible
ZIP (or optional PNG) for manual review. The frozen screenshot timestamp is
approximate and must not be used for reward attribution. Actual Windows layout and
target appearance remain unverified.

## Target evidence and independent name replay

`TargetEvidence` retains at most 32 accepted native target-frame crops
and 8 MiB raw RGB, with a sequence ID, capture timestamp, relative name
rectangle and raw pixel SHA-256. Oldest samples are explicitly counted
as dropped. Encoding is deferred until a detached atomic ZIP export.
No full client image, window identity, settings, archive or network
operation is part of this format. The collector is opt-in infrastructure;
manual editor export supports the format; automatic collection and bundle
integration are not enabled.

Replay with `python target_replay.py evidence.zip labels.json`. Labels are
independent of OCR and keyed by numeric sample ID as a string:
`{"1":{"state":"target","name":"Pincher"},"2":{"state":"no_target"},
"3":{"state":"unreadable"}}`. Reviewers should inspect frames before
labeling. Reports separate correct names, wrong names, target abstention,
false names on absence/unreadable frames, reader errors and unlabeled
samples. No synthetic labels or recognition accuracy claims are made.
Replay validates bounded ZIP structure, geometry, PNG size/mode and
pixel digests without extracting files.

The offline lifecycle accepts an optional evidence collector and records
only revision-accepted frames. It clears the collector at session begin
and counts collection failures separately; evidence failures do not
change worker decisions. Manual editor ZIP exports are independently
labelable single samples, not synchronized live farming traces.

## Event-level attribution audit

An optional audit callback emits one decision per included personal
reward, with its original event index, reward type, associated target
or abstention reason. This does not change stored rewards or normal
aggregate output. If a personal XP/SP reward has an invalid timestamp,
loot association abstains for that session because temporal competition
cannot be ruled out. XP/SP totals and loot totals are still preserved.

For independent temporal policy replay, run
`python target_attribution_replay.py trace.json`. The trace contains
capture-ordered observations (key, captured, name or explicit interrupt),
original seven-field reward events and labels keyed by original event
index. Labels are expected association names or null. Results distinguish
wrong target, false association, missed association, correct association,
correct abstention and unlabeled events. Synthetic tests exercise these
outcomes; no gameplay accuracy is inferred from them.

## Scheduling admission

`TargetSchedule` is an offline caller-owned gate with a required explicit
interval below the research continuity limit. It never starts a timer
or chooses the live cadence. It dispatches at most one sample per due
poll, never catches up missed ticks, and invalidates pending observations
on revision changes, explicit interruptions, long polling gaps or clock
discontinuities. An ineligible poll does not capture. Native capture
still has to check the current revision, focus and region independently.
Tests use a half-second interval only to verify the gate; this is not
a proposed live OCR cadence or performance claim.

Dispatch deadlines also survive pause/rebind and sample exceptions, so
rapid eligibility changes cannot cause a capture burst. Invalid monotonic
clock data explicitly resets the deadline and breaks continuity.

## Live evidence-only testing mode

In the experimental build, Settings > Advanced includes a next-session
target evidence checkbox, off by default on each launch, independent of
chat evidence. When enabled with matching calibration, the existing chat
capture thread attempts a guarded crop after accepted chat captures, at
most once every two seconds. It uses the same pause/revision gate; any
bound-area rebind retires collection until the next session. Foreground,
obstruction, identity and geometry checks remain mandatory. No new OCR
worker, target-name reader, timeline or session archive assignment is
activated. The two-second interval is an evidence-only budget, not a
recognition cadence; sparse samples cannot reconstruct continuous kills.

The retained crop buffer is synchronized for detached manual export via
the existing diagnostics worker. Export before beginning another session;
the new session replaces previous retained data. No automatic export or
upload is enabled. The explicitly requested full diagnostic bundle also
includes a standalone nested target-evidence.zip when samples exist. Crop contents may include player names or game scenery.

The disabled path adds no target polling. Enabled but not-due polls avoid
the capture lock and native work. Aggregate Tahoma diagnostics expose only
retained sample count, raw byte budget and eviction count; the full bundle
includes the detached replay-compatible ZIP, and manual target exports
require a ZIP filename and unchanged session ownership.

The name replay CLI accepts `--bundle` for the embedded target component
of a full diagnostic bundle, without extracting other files. Manual exports
freeze the sample set before the background writer starts and recheck
session ownership after both confirmation and filename selection.

## Evidence diversity retention

Live evidence uses an optional exact name-crop diversity policy. When the
32-frame or 8 MiB budget is exceeded, preferentially evict the oldest
redundant name-pixel sample outside the latest eight captures; otherwise
evict FIFO. Exact RGB crop shape/digest is not an enemy identity, and
background changes can defeat deduplication. No perceptual merging, OCR
or new ZIP schema. The recent reserve is best effort under the byte limit.
Manual evidence and existing default collectors retain FIFO behavior.
Aggregate diagnostics distinguish unique pixel crops and duplicate evictions.

## Offline target-presence baseline

`TargetPresenceProfile` tests two independently selected, disjoint native
frame anchors outside the name field. Both exact pixel signatures must
match a labeled example jointly; unknown or conflicting signatures abstain.
No guessed HP bar colors, absence from blank text, or majority override.
The bounded profile fails closed on signature saturation. Replay uses
separate source-qualified training/evaluation IDs, measures false presence,
false absence and abstention, and rejects shared IDs. Real validation must
hold out independent sessions, not only distinct IDs. This is a deliberately
strict offline research baseline, not a live classifier; no actual game
anchors are supplied or presumed reliable.

## Farming comparison details

The kill tracker can switch between all original history and the
currently selected session records in History (merged parents resolve
to unique originals). Refresh retains that scope. Details show mean
recorded XP/SP using the respective known-read counts, associated
Adena per estimated kill, distinct item count and the most numerous
item's units per estimated kill. Partial reads remain in the estimated
kill count but not in the missing field's mean. Unattributed rows do
not imply enemy yield, and zero observed values differ from no reads.
These are recorded statistics, not true drop probabilities, verified
kills or per-enemy farming duration estimates.

## Native target glyph profile (offline)

Target name masks share the existing provisional 160/190 luminance
preflight. TargetGlyphProfile reuses the strict paired segmentation
engine with an explicit threshold pair and its own isolated index.
Training requires an independently transcribed name and exact manual
group boundaries; every foreground column must be covered, joined
groups are kept intact, and ambiguous alternatives reject even equal
spellings. Only supported native 9/12-row geometry is admitted, without
resizing. Unknown shapes, contradictory labels, saturation and unsupported
geometry abstain. No target corpus is shipped, no chat glyphs are silently
imported, and synthetic unit fixtures are not training data. The existing
Tesseract reader remains unchanged in behavior and live OCR remains off.

## Independent target labelling and native replay

Run `python target_labels.py evidence.zip new-review-folder` (add
`--bundle` for full diagnostics). It creates a new local directory
with review PNGs showing the native frame, enlarged name crop and
supported threshold masks with a tight-ink column ruler, plus a blank
labels.json. It never overwrites an existing review directory. Enter
state (target, no_target, unreadable or null), exact target name and
optional manually verified glyph groups [label,left,right-exclusive].
Do not guess a boundary through joined ink. Labels are tied to the
sample pixel digest, timestamp and geometry, and stale labels fail closed.

Run `python target_glyph_replay.py training.zip training-labels.json
evaluation.zip evaluation-labels.json` (optional --training-bundle or
--evaluation-bundle). It builds only from explicit reviewed groups,
rejects repeated captures across partitions and separately reports
exact name-pixel overlap and results on unseen name crops. Reviewers
must use independently collected sessions; different ZIP names alone
are not proof of independence. No actual target glyphs are bundled.

## Bounded inventory presentation

Each enemy detail has its own loot search, name/quantity order and
48-item page controls. Only the current page creates Tk widgets and
images; all recorded item names and counts remain available. Each
associated item shows units per estimated kill, not a drop probability.
Unattributed rows and zero estimated kills have no yield denominator.
No official game artwork has been added. The visual layout requires
Windows review.

Native target profiles cache at most 128 exact packed low/high name masks
(including abstentions). The cache is process-local, cleared on every
training change or saturation, never stores RGB or persists to archives.
An optional --compare-ocr flag measures the existing Tesseract reader
separately on the same independent holdout, including disagreement,
reader errors and elapsed offline time. It never substitutes OCR output
for the native result or claims a live performance gain.

Target evidence diagnostics now distinguish due attempts, accepted crops,
guard rejection (focus/visibility/geometry or other guarded failure),
policy rejection, invalid records and exceptions, with explicit rebind
retirement. Due attempts including policy rejection consume the two-second
budget. No additional native checks, screenshot data or OCR are required
for these counters. Snapshot counts can be slightly asynchronous during
active capture; use a stopped session for final evidence accounting.

## Pre-label evidence quality audit

Run `python target_evidence_audit.py evidence.zip` (or add --bundle).
This reports crop dimensions, native ink heights, empty/solid thresholds,
edge clipping, strong-boundary mismatch, supported geometry candidates,
duplicate name pixels and retained-sample gaps. It does not invoke OCR
or infer target presence from empty text. This helps decide whether the
first live captures require revised geometry, thresholds or baseline
height support before spending time labelling. Retained-sample gaps are
not capture failures: sampling is sparse and retention may evict frames.

## Complete offline candidate pipeline

The presence classifier now has a deliberately strict orchestration
adapter. Unknown/absent frames never reach native name recognition;
only a known-present frame and a verified unique native glyph name
produce a candidate. There is no Tesseract override and no timeline
or archive mutation. `target_pipeline_replay.py` takes the same four
training/evaluation arguments as glyph replay, plus a JSON list of
two frame-relative anchor rectangles, and optional bundle flags.
It rejects shared captures and inconsistent frame/name geometry,
reports false presence/absence/name and abstention separately,
and must be evaluated on independent real sessions before any live use.

## First prospective gameplay test

See [TARGET-LIVE-TEST.md](TARGET-LIVE-TEST.md) for the evidence-only test
sequence, independent holdout procedure, privacy and capture-safety checks.
This is the next validation milestone, not an attribution release gate pass.

Legacy and empty-timeline history now streams personal events without
allocating an event list or sorting XP anchors. Invalid timestamp reasons,
partial rewards, original audit indices and totals are retained. Sessions
with observed intervals continue using the existing conservative temporal
index. This reduces avoidable history allocations, not live capture cost.

Target history searches coalesce keystrokes over a 120 ms UI-only delay.
Sort, scope and explicit refresh remain immediate. Identical visible table
projections avoid native tree rebuilds, while current row detail data is
still refreshed. Pending callbacks are cancelled on window destruction.

Selected-target detail now calculates the loot overview in one pass,
without sorting the full loot collection or creating every yield ratio.
Original-session list rows are retained when their identity/text projection
is unchanged; a selected original is restored by identity on a changed
list for the same target. Explicit archive refresh remains authoritative.

Local artwork imports can normalize a user-provided static PNG (up to
256×256 and 1 MiB), discard metadata and commit a content-addressed image
before atomically updating the local manifest. Existing invalid or
ambiguous mappings require manual repair rather than silent replacement.
No extracted game assets or inferred IDs. A failed manifest write can
leave an unreferenced image but retains previous mappings. Intended for a
single local UI writer.

In Target history, right-click an item square to choose local PNG artwork
for that exact displayed item name. Cancellation has no effect; successful
import reloads only the icon mapping and loot display, not the archive.
Windows UI testing is still needed. No artwork is bundled automatically.

The offline target profile bounds both unique threshold shapes (1024)
and distinct shape/label bindings (2048). Repeated identical training
bindings consume no extra capacity. A limit violation is atomic and
permanently saturates the profile, clearing its exact-result cache and
withholding all subsequent recognition. Conflicting labels are never
silently discarded to make an ambiguous glyph appear verified.

Closing target history now removes its own Tcl variable traces, cancels
pending searches, releases the owner's reference and drops retained archive
projections and decoded icon cache. Destroy events for descendants do not
trigger cleanup, and a replacement window is never detached accidentally.
This removes a retention path; no live process-memory saving is claimed.

The temporal attribution index now retains only sorted XP/SP timestamps,
not duplicate timestamp/index tuples and a second list. Equal timestamps
remain separate competing anchors, invalid timestamps still prevent loot
attribution, and original audit order is unchanged.
