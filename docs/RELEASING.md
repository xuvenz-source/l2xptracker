# Maintainer release checklist

The owner has authorized automatic publication of future versioned updates. The Windows workflow runs tests on pull requests. Internal integration pull requests targeting experimental also run recognition and performance benchmarks and build a portable test artifact. Publication jobs run only on main or experimental pushes or manual dispatches on those branches. Never merge an integration PR merely to obtain a test build.

1. Bump VERSION in version.py for each distributable update. Update README.md or the current user documentation if behaviour changes; keep the packaged READ ME - Portable.txt accurate. Repository-only cleanup does not require a version bump. Never commit generated ZIPs, personal settings, logs, or databases.
2. The main-branch workflow runs the full test suite in tests/, builds the portable Windows x64 program using the pinned Tesseract package, runs the frozen-app self-test, and produces a ZIP and SHA-256.
3. The release job validates the full ZIP and checksum. Direct cumulative file deltas are generated against up to eight recent public stable base versions. Each compares original and final inventories and includes only changed/new final files. Each is reconstructed and compared by delta.py; individual delta failures do not prevent publishing the full package.
4. The job uploads a draft tied to the exact tested commit, downloads its archive(s) and checksum(s), checks SHA-256 against the release asset digest, verifies archive integrity, and publishes as latest only after all required checks succeed. Older or already-published versions are skipped. A same-commit draft can be retried; a mismatched or incomplete draft is not silently overwritten. No separate owner approval is needed for each successful version.
5. If a required check fails, no automatic publication occurs. Inspect Actions, fix the problem and rerun or bump the version. Superseded historical drafts remain unpublished.
6. Keep bundled dependency notices and redistribution obligations current; the app is unsigned. Automated checks do not replace actual clean-PC, upgrade, HUD, session saving, pause/resume, or live gameplay testing with server permission. These limitations are stated in release notes. Obtain server approval before recommending use on Reborn.

The stable updater ignores drafts and prereleases and uses the latest public stable release. The opt-in experimental channel uses eligible experimental prereleases; both verify checksums. The updater selects one exact-base delta from the latest release, regardless of skipped releases. Existing clients already understand these names. Unsupported or modified installs fall back to the full ZIP. Rebuild manually under Actions → Windows tests and portable build → Run workflow on trusted main.

## Experimental integration gate

Keep the draft integration pull request separate until its exact head passes regression tests, recognition replay, benchmarks and portable executable self-tests. Download the ZIP and checksum from the successful Actions build artifact for controlled gameplay verification. Extract to a separate installation folder, disable automatic updates during testing, and back up the shared settings/history first. Close all other tracker instances (older builds may not honour the lease). A separate installation does not isolate history. Do not publish merely because synthetic tests passed; verify session start, HUD visibility, reward accounting, pause/resume, stop/save, and reopen on the intended Windows environment. Bump the version if a release or draft with that version already exists. The experimental publish job is separate from stable. It always publishes a full verified archive and may attach direct deltas from up to three recent public experimental bases. Both base and target must declare the experimental channel in their frozen self-test reports, and reconstruction must match the final package inventory. Uploaded deltas and checksums are downloaded and compared before publication. A failed base only omits its patch. Older experimental clients still download the full package; clients with incremental support use a smaller compatible same-channel patch when present. Channel switches always use a full package. Offline archive restoration is not a supported UI feature yet.


## Final efficiency audit candidate (v0.63.1 experimental)

The efficiency PR targets the verified v0.63 integration branch; its internal PR workflow now runs all regression tests, the combined audit benchmark, recognition replay, history/HUD benchmarks and the frozen portable build. No public release job runs on this PR. The combined benchmark checks parity of live statistics and monster counts, review classification reuse, and disposable archive checkpoint integrity. It excludes gameplay capture and UI timing.

Before gameplay testing, verify the exact candidate commit's Windows workflow and download the full portable ZIP and checksum from its artifact. Back up shared settings and history, close other installations, and extract the entire ZIP to a separate writable directory. Disable automatic updates while testing. Test start/stop, HUD visibility, pause/resume and focus loss, XP/SP/Adena and item accounting against visible game messages, OCR review approvals, reset, saved session reopening and both themes. Check diagnostic logs and performance telemetry after the session. Obtain server permission for tracker use.

Checkpoint optimisation retains complete JSON snapshots, but serialises outside the SQLite write transaction, uses compact JSON and avoids an unchanged payload rewrite. No migration or incremental database journal is introduced. The review cache is session-local and drops resolved entries. A broad rewrite of tracker.py, disk journal migration, and sharing native foreground/input safety checks are deferred; they are not release prerequisites. Live accuracy and CPU/memory performance remain to be established on the actual gaming PC.

## Embedded updater transition

The v0.63.5 bridge packages the one-file updater under _internal/updater and retains the old top-level helper for compatibility with v0.63.4 and earlier clients. The application selects the internal helper, copies it into a fresh temporary directory and executes it there. The builder smoke-tests that extracted copy and validates the clean layout before adding the bridge copy. Do not manually remove the top-level helper from a bridge installation; its manifest includes it.

For builds after v0.63.26, the owner has opted to retire the transitional top-level copy. The default builder now packages only the embedded helper and validates the extracted archive. The old --embedded-only option remains accepted as a no-op for existing build scripts. A pre-bridge updater cannot validate an embedded-only target: manually extract the full ZIP into a fresh directory if updating from v0.63.4 or earlier. Do not manually delete the helper from existing bridge installs or modify published releases. The bridge-aware updater and rollback validation remain supported.

The updater retries only Windows directory access/sharing errors for up to 15 seconds per rename. It marks its own staging folders, retires failed stages only when the old installation is still valid, and prunes explicitly abandoned stages for the same installation after success. Unmarked historical staging folders and active or foreign stages are not automatically removed. Never prune rollback backups or diagnostics as staging files.

## Experimental download retention (v0.63.45)

After a verified experimental publication, the serialized publishing job retains the three newest published experimental release records, including the current download and two rollback versions. Older experimental release records and attached binaries are removed; Git tags, source history, stable releases and drafts are preserved. Clients outside the retained delta bases can still obtain the latest full portable package. The retention helper defaults to a dry run and fails closed if the newest target or retained package/checksum metadata is missing or ambiguous. A retention failure after publication does not undo the published release; investigate the workflow before retrying maintenance.


## 0.63.46 experimental verification

This candidate includes native HP/MP mask variants verified from the 0.63.45 diagnostics, exact capture overlap and OCR preprocessing optimizations, bounded caches, native HUD resource ownership, session persistence and history restoration safeguards, diagnostic export recovery, and hardened updater staging. The evidence release gate runs under unittest discovery; it rejects wrong recorded reward candidates, lost established numeric coverage, invalid suffix acceptance and native vital fill-guard regressions. Run `python evidence_release_gate.py` for a separate deterministic report. These fixtures are recorded foreground masks and synthetic controls, not independent live accuracy measurements.

For first gameplay validation, preserve a backup of shared session history, verify HP/MP current/maximum and percent against the player frame (especially low MP), check XP/SP/Adena and stacked loot against visible messages, and test focus loss, pause/resume, HUD movement, reset, save/reopen, evidence snapshot and full diagnostic export. Compare opt-in resource reports over comparable session lengths. The unresolved low-MP fill mismatch is deliberately not accepted as a valid native numeric pair. No live CPU or memory savings are guaranteed. Check the actual release ZIP and SHA-256; experimental publication remains gated by the independent Windows test, frozen executable and package verification workflow.


## 0.63.47 experimental verification

This candidate retains strict reward, loot and vital verification while improving exact Small-font XP glyph coverage, reducing repeated reward-mask construction and glyph segmentation work, and reusing paired yellow-stack results within a single capture. A narrowly scoped personal yellow-stack recovery requires a complete exact native line and three agreeing OCR claims. Conflicting names or amounts remain in Reviews; native suggestions are not automatic credits.

The standalone evidence release gate now includes retained 0.63.46 production cases: 236 and 237 XP/9 SP, 23 yellow rows (including a cash negative control), and three exact mana-pair masks representing twelve observations. Joined-character overlays and adaptive threshold-boundary comparison remain offline research only. The broader research candidate counts do not describe runtime coverage.

For live verification:
- Compare 236/237 XP and SP against visible messages, including partial or withheld reads.
- Compare stacked Wooden Arrow, Varnish, Iron Ore and Adena against the visible quantities; confirm review suggestions do not change totals before approval.
- Watch low MP, current/maximum values and fill agreement; unchanged incompatible native pairs retain an independent OCR attempt, then may wait six seconds after a failure. Changed inputs retain ordinary scheduling. Never display a fill-incompatible pair as verified.
- Enable opted-in OCR evidence and resource diagnostics, exercise snapshots and the full diagnostic export, and compare fallback attempts, individual OCR calls, HUD timing and process working set over comparable sessions.
- Confirm pause/resume, focus loss, HUD movement, reset and save/reopen; back up shared history and settings before testing an update.

Do not treat offline fixture recovery, fewer mask builds or research-only candidate counts as measured live accuracy or CPU savings. The latest candidate must pass Windows tests and the separate frozen executable/package verification before distribution. Publication is separate from this preparation step.


## 0.63.48 experimental verification

This candidate introduces character-organised History sections (one-time name crop calibration, preview only until two accepted live captures agree), explicit automatic/manual destinations, and a recoverable updater folder-lock dialog. The updater retains a verified stage for safe first-rename retry; updates from an older installed helper still use that helper's behaviour.

Recognition changes include the repeated exact lower-threshold XP 9 and historical context glyph consolidation, per-row reward/item mask and strict geometry reuse, shared exact numeric path search, exact vital pair reuse, and a sparse static globe reflection cache. The 13:28 replay gate requires at least nine correct native 299 XP/13 SP observations out of ten (five recovered partials), forty invalid reward controls rejected, and fifteen exact native HP/MP pairs with incompatible production fill still withheld. Green loot audits are research-only, not automatic spelling or quantity correction.

For first live verification:
- Calibrate the name area and check the preview; start a session, wait for live confirmation, save/reopen, test a second character and manual History root/custom folder placement.
- Confirm 299 XP/13 SP and reviewed Varnish/Iron Ore against the original messages; verify partial rewards and manual review do not double count.
- Enable evidence collection and capture a representative range of successful and failed HP/MP values. Successful native control samples are now included even when no misses occur. Moderate/relaxed colour profiles remain diagnostic only.
- Compare globe appearance, native fallback counts, reflection-cache utilisation and resource measurements over similar sessions.
- Preserve diagnostics and shared history during updates; exercise the new retry flow when updating FROM a build containing the new helper. A persistent Windows lock may still require closing Explorer or a diagnostic viewer.

Require the Windows regression suite, evidence gate, frozen executable and updater validation, portable package checksum, and publication workflow before calling this release available. Replay counts are not independent gameplay accuracy or CPU measurements.

## 0.63.50 experimental verification

This candidate introduces an experimental native-only second chance for
HP/MP colour-fill conflicts and missing fill. It requires the existing
Tahoma opt-in, exact native digit agreement and a compatible endpoint
estimated from two fixed colour masks. Existing verified native and OCR
readings take precedence; the alternative fill never enters OCR or
generated-glyph verification. Weak anchors and incompatible pairs still
abstain. Original fill diagnostics and scheduler counts are retained
alongside endpoint candidate counts.

The 07:55 UTC evidence includes the visually verified 148 Adena miscredit
(previously 146), 143 Adena, Antidote and 30 Bone Arrow witnesses. Earlier
05:25 evidence contributes exact XP/SP and Blessed Spiritshot witnesses.
These are narrowly scoped complete paired foregrounds, not universal
digit or spelling correction. The frozen fill estimator was compatible
with 11 of 13 distinct fresh previously unresolved observations and all
nine native success controls; two weak-anchor HP cases abstained.
Recorded numeric claims are not independent ground truth.

This build also consolidates glyph preprocessing, bounded palette and
vital caches, globe scanlines, snapshot copying, and developer archive
replay. Archive replay preserves previously credited partial fields and
matches recorded prepared OCR images; old exports lack explicit PSM
metadata. The exact 56-commit functional head passed Windows regression
tests (1798 run, two skipped), replay and benchmarks. No live CPU savings
or clean-PC compatibility are inferred from these tests.

For first live verification, keep experimental updates enabled and back
up history and settings. Compare both orbs' exact current/maximum against
the game at low, intermediate and full resource levels; check focus and
pause, capture loss and changed maximum values. Compare 148 Adena and
other 6/8 ambiguities, Blessed Spiritshot, Antidote and stacked arrows
against visible messages. Collect recent snapshots and full resource
diagnostics, including endpoint candidate counts and original fill misses.
Weak-anchor HP failures and unseen chat variants remain unresolved.
The owner explicitly authorized publication for further gameplay testing;
the experimental push must independently pass the Windows test, frozen
application, updater and verified package publication gates. The stable
channel is unchanged.

## 0.63.51 experimental verification

This release follows the first 0.63.50 live diagnostic bundle (11:31 UTC).
It retained 7688 accepted vital captures, 868 compatible native endpoint
recovery candidates and zero vital OCR calls. The candidate counts are
not independently verified accuracy or necessarily displayed readings.
Thirteen accepted chat images matched their visible events; the reviewed
Blue Diamond Necklace Gem receives an exact paired foreground witness,
not a generalized name or quantity correction.

Capture preflight rejects known unavailable clients before opening MSS.
Viable clients retain the full before/after grab validation and policy
revision guard; their metadata checks are slightly more numerous.
Polling cadence and manual-pause HP/MP behavior are unchanged. Covered
background windows still require the established desktop/occlusion
checks. New bounded failure reason counters and skipped-context counts
allow real efficiency measurement, not a presumed CPU reduction.

Consecutive missing-fill recovery reuses exact current digit geometry,
and opted-in diagnostics share the owned centre crop and luminance
threshold masks. New darker comparison masks are collected only for
weak-anchor missing-fill research and the existing bounded native
success sampler. They do not authorize any live fill or numeric value.
The first-display source counters distinguish monitor outputs from
recovery candidates; superseded captures and later updates do not add
another first display. Monitor output does not prove HUD visibility.

First live checks: compare low HP/MP and current/maximum values against
the game, confirm visible HP/MP updates during manual pause, minimize
and restore the game and test covered/background capture, verify
Blue Diamond Necklace Gem and ordinary loot, and exercise recent/full
diagnostics. Back up history/settings, check pause/resume and save/reopen.
Compare capture reason counts, preflight skips and CPU over comparable
tracking/paused intervals. Dark masks require fresh evidence and
successful comparison controls before any recognition policy change.

The exact 24-commit functional head 07d91f18 passed Windows CI
47817383524 (1813 tests run, two skipped, no failures). The owner
authorized the next experimental release. Require independent release
push tests, frozen executable/updater checks, verified full package
and successful experimental publication. Stable remains unchanged.

## 0.63.52 experimental verification

This candidate incorporates the final 0.63.50 evidence and two successive
0.63.51 bundles (14:13 and 14:57 UTC). Eighteen additional exact paired
chat foreground witnesses cover nineteen disputed or partial observations
(one Charcoal pattern repeats). These are verified complete foregrounds,
not universal spelling, digit or quantity corrections. The later 0.63.51
bundle contains eight new accepted chat images, all visually consistent
with their credited events, and no new retained review pattern.

The later 0.63.51 bundle has 12288 first monitor outputs: HP 12118 and
MP 12194 exact native outputs, including 1989 endpoint recoveries across
both bars. These are selected monitor outputs, not independently verified
accuracy or proof of HUD visibility. The frozen endpoint agrees with all
16 retained original fill conflicts and three missing MP observations.
Production-native readings take precedence, including HP293/582 where
the endpoint abstains. New maxima 622 HP and 239 MP and unknown digit
captures are preserved in exact regression fixtures. Weaker colour masks
remain diagnostic-only; observed near-full background false positives
veto promotion. No threshold, acceptance or sampling cadence change.

Covered background regions can now be rejected before opening MSS; clear
regions still require the full pre/post capture and revision guards. The
extra occlusion test on clear background captures has a cost. Bounded
capture-worker duration counters distinguish accepted, stale, preflight
and other unavailable outcomes. These overlap vital_capture timing;
do not add them. Capture-local colour masks, geometry, occupancy and
centre RGB identities are shared without persistent reader retention.
Resource report preparation and synchronous atomic checkpoints avoid
redundant copies; disk writes can still delay the UI. Classic and ornate
globes reuse bounded geometry/wave caches and retry a retired surface.
Offline archive replay verifies explicit OCR preparation profiles, exact
digit masks and dark-colour negative controls, without live authority.

First live checks:
- Preserve a backup of history and settings. Verify update, save/reopen,
  manual pause/resume and focus changes.
- Compare exact HP/MP current/maximum and percentage against the game,
  including low resource values, changed maxima and unknown readings.
- Exercise covered, minimised, visible background and focused captures.
  Compare preflight skips and capture-worker costs over comparable runs.
- Check 148/168/128/178/181/219 Adena, 761 XP/37 SP, Charcoal,
  Blue Diamond Necklace Gem, Antidote and D-grade Soulshot.
- Verify classic and ornate HUD appearance and recovery after moving,
  resizing or changing display configuration; export full and recent
  diagnostics with both evidence collection and resource monitoring enabled.
- Compare resource usage and GDI/USER endpoints, including pause
  transitions; working-set changes do not prove a leak.

The exact 51-commit functional head 4d65dde passed Windows CI 47848657938
(1843 tests run, two skipped, zero failures). The owner authorized
experimental publication. Independently require Windows tests, frozen
application/updater verification, portable package checksum and successful
publication. No measured live CPU reduction is claimed. Stable unchanged.

## 0.63.55 experimental release candidate

Feature freeze: the candidate consolidates the final 0.63.53 and
0.63.54 evidence, exact mask reuse and recognition geometry, bounded
vital caches, HUD totals formatting, experimental index storage,
resource timing registration and target-evidence preparation.
No new database schema, updater protocol, capture worker, automatic
target attribution, or relaxed reward/fill acceptance policy is
introduced. Existing portable layout, archive location and stable
channel remain unchanged.

The four reviewed yellow digit shapes, sixteen yellow name shapes,
three blue consumable shapes and two green item shapes are fixed
evidence-only comparisons, not reward authority. They run only in
the applicable experimental evidence path. Historical training
replay and same-recording held-row comparisons do not establish
independent gameplay accuracy. The new resource timer names expose
their cost. Weak-anchor HP and detached or incompatible colour
regions still require fresh calibrated evidence.

The 90-commit functional checkpoint 0bf301d passed Windows CI
48126576817 (2106 tests, two skipped). The final 98-commit functional
head 95943fb passed Windows CI 48128192652 (2113 tests run, two skipped,
no failures). Versioning, frozen smoke checks and packaging workflow
changes require a separate exact-head run.
The exact development PR (dev/06355-evidence-review -> experimental)
is now eligible for the read-only Windows portable build and real
incremental reconstruction gate. Verify the candidate version is
unused, frozen tracker and extracted updater self-tests succeed,
and the packaged app identifies itself as 0.63.55 experimental.
The frozen tracker tests the reviewed glyph indexes and blank
negative controls; source-only training tools are not required.
The final ZIP must pass checksum and updater extraction validation.
Reconstruct against the most recent eligible published experimental
base (expected 0.63.54); an absent or uneconomical delta does not
invalidate the full installer. A successful integration artifact
does not publish a release or confirm a live installation upgrade.

First gameplay verification after package validation:
- Back up the shared archive and settings; close all tracker instances.
  Test an existing 0.63.54 installation update or a separate full
  portable extraction. Never run two versions against shared history.
- Compare XP/SP, Adena, items and consumable messages against visible
  gameplay. Check withheld 89/82/80/80 cash, Red/Blue/Black Cross
  Badge, Soulshot D-grade, Animal Skin and Necklace of Devotion Chain.
  Comparison agreement does not by itself authorize a reward.
- Verify HP/MP exact current/maximum and estimated percentage at low,
  intermediate and full levels, changed maxima, manual pause, focus
  loss, minimization and restored capture. Collect native misses and
  success controls; never interpret weak colour masks as verified fill.
- Check both globe and numeric HUDs, session totals, settings,
  pause/resume, reset, stop/save and History reopen; compare resource
  reports at similar session lengths and states.
- Opt in to target-frame evidence if calibrated. Capture a varied
  selection of enemy names and empty/unreadable controls; export
  full diagnostics and recent snapshots. Selected targets are not
  verified kills, and no target-aware accounting is enabled.
- Confirm update preserves local diagnostics and settings/history,
  and review any migration or rollback warnings.

Keep the PR unmerged until the exact candidate passes tests and
packaging. Publication is a separate explicitly requested action.
No clean-PC/live game compatibility, measured Windows resource
reduction or new recognition accuracy is claimed by this gate.


## 0.63.56 experimental release candidate

Consolidates the diagnostic consent and export UI, sparse calibrated
target frame evidence retention, chat alignment provenance, offline
10px target glyph and reward replay, target attribution regression
coverage, and lazy HP/MP fallback mask preparation. The new diagnostic
preference requires explicit consent even after upgrading from older
separate settings. The prior two persisted flags are mirrored for
rollback; old archives remain readable. Existing session history and
calibration are not migrated. Target recognition and automatic target
kill attribution remain offline research, not enabled gameplay features.

The 145-commit combined CI initially reported 2205 tests, three failures
and two skips. All new lazy OCR tests passed; the failures came from
legacy synthetic masks injected at the superseded eager mask hook.
The fixtures now inject the same masks at the actual staged builders;
expected independent votes, image reuse and audit counts are unchanged.
Require a clean rerun, recognition and performance benchmarks, frozen
application/updater self-tests, candidate version availability and real
same-channel delta reconstruction before merging. Publication must
independently verify the experimental package and uploaded checksums.
No stable-channel publication is requested. Actual gameplay and clean-PC
compatibility are not established by CI.

First live verification: back up shared settings and history, update
from 0.63.55, explicitly re-enable unified diagnostics while stopped,
verify chat XP/SP/Adena/loot and HP/MP against the game, pause/resume,
stop/save/reopen, test full and recent exports, confirm target-evidence.zip
appears when calibrated, and check resource reports. The two added mask
stage timers measure actual worker preparation, not subprocess CPU or
measured overall performance savings. Gather different enemy names and
no-target frames before considering live target recognition.
