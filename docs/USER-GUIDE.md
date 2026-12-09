# User guide

This describes the v0.61 Prestige source interface; earlier installed releases may use tabs or slightly different labels. Check the version on the main window and the published release before troubleshooting.

## First session

- Extract the full portable archive and launch the tracker. Keep its installation folder dedicated to the application.
- Use windowed/borderless Lineage II and keep system chat visible, scrolled to the bottom and unobstructed.
- Open Bound areas (or Settings → Tracking → View / edit bound areas). Focus the game when prompted. Draw around the system-message panel, including its border, and choose Auto-fit chat. Check the fitted outline before saving; manual text-only selection remains available. Do not include the separate world chat panel. See [calibration](CALIBRATION.md).
- Start the session. Existing chat is a baseline, not newly earned loot. Pause/Resume and Stop share the same session controls as the HUD. Stop lets queued OCR finish before saving. Reset saves the prior session and starts a new one; avoid combat during the transition.

The timer normally continues while the game loses focus. Capture only reads safely visible pixels; minimised or covered chat cannot be recovered. Enable pause on focus loss in Settings → Tracking if preferred. Resizing or changing chat layout can require recalibration.

## Workspace

- **Overview:** live rates, level progress, current default monster and a circular progression indicator and selectable rolling charts of session-average XP, gross Adena and kills/hour, sampled during live tracking.
- **Progression:** XP/level forecasts, SP balance and estimates; enter level and XP manually or configure automatic status OCR in Settings → Player status. Stale automatic progress is marked.
- **Loot & Adena:** recorded item quantities, estimated sell values, consumable activations, known costs and desired drops. Double-click a row to edit the current session; defaults apply to future sessions. Unpriced costs are not assumed free. Estimated item sale values are separate from observed Adena.
- **Monster Library:** import and verify monster level, base XP/SP and drop table; select active monsters and optionally a default, then Apply selection. Exact unique reward signatures take priority when enabled under normal solo/full-stamina conditions. Otherwise positive personal rewards may use the default even in a party. Defaults are assumptions, not verified identities. Choose No default to disable. Use the manual Reduced rewards control before a reduced-reward period (or for the next session when idle). Marked periods disable normal solo and party signature matching and learning; explicit default/manual assignments and actual XP/SP/Adena and kill totals are unchanged. The choice carries through a live session reset but is not a saved preference or automatic stamina detector. It does not retroactively edit earlier captures. Changes apply to future captured rewards; Reviews can bulk-assign existing unidentified kills with confirmation. Manual corrections are preserved. Drop waits are statistical averages, not countdowns or guarantees.
- **Party:** accepted named loot messages automatically populate Detected loot recipients, including temporary characters. No roster setup is required for observed loot. Use Remember selected contact to save a name without changing the roster. Configured teammates and presets are optional; roster changes during a live session create new tracking periods. Observed recipients do not establish join/leave times, full party size or equal-share eligibility. Equal-share Adena estimates are not observed rewards.
- **Session History:** create sections/folders, drag sessions to organise or merge, rename and export. Merged reports count original sessions once. Folder deletion preserves contents; report deletion preserves originals. Open an original for corrections or price edits.
- **Reviews:** approve or dismiss uncertain OCR; previously counted partial XP/SP is locked. Monster identification reviews support bulk assignments and explicit signature learning only for verified normal rewards. Wrapped Sweeper messages require verified adjacent physical rows and agreeing OCR claims. Uncertain captures remain in review; never guess the recipient or quantity.
- **Activity Log:** accepted and ignored lines and recognition warnings.

Press Ctrl+K for quick navigation to pages and common settings.

Use the sidebar collapse button to switch between full navigation and the compact icon rail; the selection is remembered. Hover or focus a navigation button to see its name in the header. Session Start, Pause, Stop and Reset are in the top toolbar; the dashboard's Current session panel displays statistics only. The chart selectors run XP, SP, Adena, Loot and Kills from left to right; hover for full hourly values.

Settings → Tracking contains binding and pause behaviour; Settings → Recognition contains chat text size, line spacing, colour calibration and experimental recognition options. Activity Log → Show filters accepted rewards, reviews/warnings or other messages without removing retained log entries, recorded rewards or exported data.

## Floating HUDs

The compact main HUD contains Pause/Resume, Reset, lock and gear. Its cog includes tracker visibility. XP/SP, Adena/Loot and optional HP/MP panels each have a toolbar and scoped settings. Hiding a panel does not pause tracking.

Double-click a padlock to unlock, drag the body and click the padlock to lock. Move panels away from chat and calibrated status regions. Settings → HUD controls global visibility, opacity, font size, widget order, presets and layout. Each tracker gear offers its own rows and visible widgets. Net Adena/hr subtracts known consumable costs; an asterisk indicates unpriced uses.

For HP/MP, use Settings → Player status → Select player frame, draw around the compact frame and choose Auto-fit player. Save the verified regions, then enable Show HP/MP in the main HUD gear. A `~` value is an estimated bar percentage; a dash means unavailable. The separate HP/MP HUD has its own position, visible widgets and row arrangement. Choose Numbers or Globes in the HP/MP gear → Display style; HP text and MP text independently offer Value, Percent or Both (default). Globes are independent transparent overlays with text inside each circle. Use Main HUD gear → HP/MP and globe settings to move or resize either globe (80–240 px). Drag the temporary bar above the globe in game, then click its padlock to save and hide the bar. A missing exact value stays a dash; estimated percentages keep their ~ marker. No animated liquid effects yet.

## Updates and support

The portable updater checks on startup and every 30 minutes, installs published stable releases while idle by default and restarts the app. Disable automatic installation or adjust backup retention in Settings → Updates. Compatible versions use verified direct deltas; a full ZIP is the fallback. Do not launch the bundled helper manually.

Preferences and history are stored separately from the installation.

**Diagnostics:** Settings → Advanced → Collect diagnostic information enables the complete bounded diagnostic recorder. Enable while stopped, before starting a session. The one preference covers OCR row images and alternatives, HP/MP threshold-mask observations, CPU/memory and application resource samples, and target-frame crops on Experimental when the target frame and name region are calibrated. No separate target or resource opt-in is needed. Target collection still requires an eligible visible game capture. Recognition, tracking and live resource display continue normally when recording is off.

The new setting is off by default, including on upgrade from older separate diagnostic preferences. Confirm it once to authorize all of these data types; the preference is then remembered across launches. Changes are allowed only when tracking and diagnostic export are idle. Existing evidence files are not deleted. Images may contain player or target names; everything remains local and nothing is uploaded automatically.

**Export diagnostics:** Select All retained (default), 5 minutes, 15 minutes or 30 minutes and click Export diagnostics. One ZIP is written directly to the local diagnostics folder. If that folder cannot be written, choose an alternate destination when prompted. A successful full retry clears a failed automatic save for the same stopped collection; recent snapshots do not. A full bundle contains the current retained OCR evidence (including the latest queued chat crop when available), full recognition/performance report with retained HP/MP masks, resource JSON, and target-evidence.zip when target samples are available. Aggregate counters may span the application lifetime. No saved session archive or preferences file is included. Review the ZIP before sharing.

A recent export contains only bounded retained chat rows, resource intervals, HP/MP observations and target crops within the chosen window; target windows use UTC recording time. No full queued chat crop or lifetime counters are included. Resource intervals can begin before the window; repeated vital observations may have rate-limited timestamps. Target samples remain sparse and do not establish kill attribution. Nothing is reset by export. A recent export may overlap an earlier one.

When an opted-in session stops and both workers drain, one full diagnostic bundle is automatically saved locally, replacing separate automatic OCR/resource files. Resource samples recorded only while idle after the final session can be exported manually before closing. If automatic export fails, export the retained evidence manually before resetting or closing. Session history is still saved.

Resource recording aims for 500 ms samples, including idle and paused periods while enabled. It retains up to 7,200 recent samples, 128 recent CPU spike intervals, and up to 64 delayed and RAM-jump intervals each, with lifetime aggregates. CPU is relative to one logical core and excludes OCR subprocesses; operation timings can overlap. Working-set changes and delayed samples do not establish a leak or UI freeze. The full bundle retains the existing resource JSON schema and recognition diagnostics for offline tooling.

This tool estimates performance from visible messages; OCR, non-kill XP, shared damage, reward changes and missed messages affect accuracy. Test against in-game totals with staff permission before relying on results.


Update channels: Stable is the default. Settings → Updates → Experimental opts into prerelease builds. Return to Dashboard to confirm a channel switch. Switch back to Stable the same way. Channel changes download a verified full package and keep an installation backup; session history and settings remain separate. Experimental releases may contain bugs or inaccurate tracking. No automatic telemetry.


Experimental v0.61.6: Settings → Advanced → Session archive offers an integrity check (read-only, no automatic repairs) and an export of the saved SQLite archive to a new file. Stop tracking before exporting. It includes saved game data and may contain names or chat; do not share blindly. Backups do not include application settings or calibration. Existing archives remain in the same format.


Experimental v0.62 — Prestige dashboard, first implementation of the approved redesign: four headline XP/SP/Adena/loot cards, five chart series (including existing kills), a live current-session panel, recent loot, an ornate progression ring, a gold-accented sidebar without castle artwork, and retained farm/drop panels and global controls. Loot headline counts personal item quantities, not currency or consumable activations; recent loot shows recorded item/currency events in the latest 256 events. The chart shows actual session-average rates, never invented samples. Full totals remain in the session panel. Existing light mode, history, review, capture and update controls remain. The native widget implementation approximates the mockup; custom artwork, richer card borders, resource telemetry and final responsive polish are separate work. No database or recognition changes.


Experimental v0.62.1: Settings → Appearance offers Classic (default for existing preferences without a theme) and Prestige. Both support independent dark/light mode; switching is immediate and retains the same dashboard widgets, live session and HUD configuration. Classic uses neutral blue accents, compact tables, sans-serif headings and hides decorative metric sigils. Prestige retains gold detailing and ornate progression. No schema change. Returning to old Stable may discard the extra theme preference if its appearance settings are saved.


Experimental v0.62.2: headline metrics reflow to two columns when space is limited, and the current-session panel moves below the chart rather than crowding it. Recent loot refreshes on corrections to recent events as well as appends. History summary synchronises text layout when supported by Tk; regression test verifies the actual final line is visible rather than relying only on estimated scrollbar fractions.


Experimental v0.62.3 adds native vector metric icons, layered chart shading in Prestige, and a chart hover readout for both desktop themes. Session and recent-loot rows use flat inner frames rather than nested card borders. No new dependencies, artwork files or tracking changes. The chart still reports session-average rates at actual recorded sample times.


Experimental v0.62.4: the desktop status strip shows tracker-process CPU (100% equals one logical core), Windows working-set memory, current queued OCR batches and recent median OCR call latency. CPU and memory exclude child Tesseract processes; unavailable readings display a dash. Values refresh at most every two seconds, locally, and do not affect tracking decisions. Prestige cards gain layered metallic edge trim; Classic uses a minimal divider and sans-serif metric numbers. No new dependencies.


Experimental v0.62.5 begins secondary-page polish: History has a themed toolbar and saved original-session count; Reviews has a themed filter bar, explicit evidence heading and horizontal table scrolling; Settings has clearer introductory hierarchy. Both desktop themes share the same controls. The trim test now explicitly sizes its host window rather than testing a one-pixel-wide decorative canvas.


## Automatic session history protection (integration preview)

The tracker attempts one validated automatic session archive snapshot per UTC calendar day while idle. It checks shortly after startup, then hourly when idle, and retries the eligibility check every five minutes while busy. Tracking, pending OCR, updates and open dialogs defer the backup. Starting a session, closing or installing an update is temporarily blocked while the snapshot is being created.

Settings → Advanced → Open automatic history backups opens the dedicated local session-backups directory. Up to seven healthy managed snapshots are retained; damaged snapshots, unrelated filenames and manual exports are not deleted by routine retention. A new snapshot must pass SQLite and archive-content validation before any older healthy snapshot is removed. Failures are recorded in the diagnostic log. Existing manual archive export remains available. These snapshots cover saved history, not settings or calibration, and do not protect against disk failure. Copy important backups to a separate trusted drive. Automatic restoration is not available in this integration preview.


The integration preview also acquires a single-instance lease before opening history or checking startup updates. Other current builds sharing that archive cannot run simultaneously. Older builds may not honour this lease, so close them before using the tracker. Offline restoration is being tested against disposable archives only; there is no restoration button or supported end-user restoration procedure yet.


## Automatic character sections

In Settings → Player status, auto-fit the complete compact player frame (including the character name). Select **Select character name…**, draw a tight rectangle around only the name with blank margins, and save the bound areas. This is a one-time calibration per compatible game layout; the tracker reads the selected field from its existing player-frame captures. After saving, Player status shows a preview of the name from the calibration screenshot, or an unreadable/reselect message. A preview is not session attribution; live confirmation is still required. It requires two agreeing OCR votes on each of two accepted captures. Unsupported, unreadable or ambiguous names remain unidentified.

Session History → New logs here… → Automatic character sections enables automatic organisation. New sessions may begin as checkpoints at the root, then move into a uniquely named matching top-level section when their name is verified. A manually selected destination, explicit History root setting or manual move is respected. Older sessions are not guessed or automatically reclassified. Search and session details include the saved character name. The current implementation recognises conservative ASCII character names only. If a different character is confirmed during an existing session, stop and start a new session; the existing session keeps its original name and carries a character-change warning. Character names are saved locally with session history, not included in aggregate diagnostic telemetry.


### If Windows blocks an update

An open File Explorer window in the installation or diagnostics directory, a diagnostic file viewer, a terminal or another process may prevent Windows from renaming the installation. The updater retries temporary sharing errors automatically. If the first rename remains blocked, the update manager shows **Installation folder is in use**. Close the listed windows/files, leave the tracker closed, and choose **Retry installation** to reuse the verified download. Or cancel and reopen the previous tracker normally. No forced process termination or folder deletion is attempted. Other installation failures retain the existing rollback procedure. This recovery is available when updating from a build containing the new updater helper; an older installed helper cannot acquire it retroactively.


### HP/MP fill comparison controls

When diagnostic collection is enabled, the vital diagnostics also retain a small sample of successful native readings. Each bar contributes at most six samples per capture context (one per 20% fill band, plus full), with at least five seconds between expensive capture attempts. A band's successful sample can be refreshed after four minutes, keeping its previous valid sample until a replacement is verified. This improves coverage of recent evidence snapshots without increasing the six-entry capacity. The report includes exact numeric and colour threshold masks and their candidate fill measurements, but no full player-frame screenshot or character name. These are production-compatible comparison controls, not independently verified true HP/MP values. They help test alternative colour profiles against both successes and failures. Turning off evidence collection clears them. They never change the displayed HP/MP or authorize OCR fallback results.


The active-band colour comparison in HP/MP diagnostics uses the left-hand coloured track to estimate usable bar height. It runs only when preparing opted-in diagnostic evidence and does not change the production fill measurement or displayed numbers. Repeated OCR failures for the exact same signature and fill, with a current native digit/fill conflict, retain the six-second first retry but subsequent retries are deferred to twelve and then at most twenty-four seconds. Changed inputs retain ordinary scheduling. This reduces futile repeated work at the cost of potentially delaying recovery on an unchanged failed input; native recognition and fill display continue on fresh frames. The scheduler reports backoff ticks, not a measured number of avoided OCR calls.

### Experimental 0.63.50 native HP/MP recovery

With experimental Tahoma recognition enabled, an exact native current/maximum
reading may recover from an unavailable or incompatible original fill using a
second colour endpoint comparison. Existing verified native and OCR readings
take priority. Uncertain digits, weak colour anchors and incompatible values
still abstain; the alternative does not authorize OCR or generated glyphs.
The optional diagnostic report preserves the original fill and counts native
endpoint recovery candidates separately. Check both values against the game,
particularly at low health or mana, and collect evidence if they disagree.

The release also includes exact recognition witnesses for observed XP/SP,
Blessed Spiritshot, Antidote, Adena and arrow-stack messages, and offline
preprocessing/cache improvements. These do not guarantee recognition of
unseen variants or live CPU savings.

### Experimental 0.63.51 capture efficiency and diagnostics

The HP/MP monitor checks whether the calibrated game client is usable before
opening the desktop capture context. A usable client still goes through the
existing full checks before and after a screen grab. The capture interval and
manual-pause behaviour are unchanged. The full diagnostic report distinguishes
minimised/unavailable windows, focus-policy rejection, changed client size,
geometry failure, covered or off-desktop regions, capture errors and policy
changes. Counts apply to current-generation unavailable results only; stale
results remain separate. Preflight skips count failures that avoided opening
a screen context, not measured CPU savings. No window title, coordinates or
exception message is included in these counters. The display-source field also
distinguishes an actual native endpoint recovery from ordinary native readings.

When the existing fill and paired endpoint both lack a reliable colour anchor,
opted-in diagnostic evidence also includes two darker chromatic threshold
masks and their row/column counts. These are research samples: dark background
pixels can be indistinguishable from a nearly empty resource bar. They do not
authorize any displayed reading or alternative fill estimate. The existing
four-observation missing-fill capacity per bar is unchanged; distinct weaker
masks can be retained even when the original threshold masks are identical.

The bounded production-native success sampler also records the same two
dark masks, at its existing refresh cadence, so that weaker colour noise
can be compared against known-compatible readings. Ordinary live
recognition does not compute the additional masks.

The scheduler's first-display counts classify the first monitor output
for each fresh accepted capture that reaches the output loop. They
separate original native, native endpoint, cached OCR, provisional,
fill-only and missing-fill readings. Captures superseded within a single
tick are not counted, and later OCR updates or repeated ticks do not
double count a capture. This measures monitor output, not actual HUD
visibility or independent accuracy.

### Resource report preparation (experimental 0.63.52)

Manual resource exports and diagnostic bundles still capture detached,
point-in-time reports before starting a writer thread. Resource timeline
copies avoid redundant copying of immutable JSON scalars while retaining
independent nested lists and dictionaries. Automatic resource checkpoints
remain synchronous and atomically replace the same local report; they
serialize the UI-owned recorder rows directly without a redundant detached
copy. The recording cadence, retained history and exported JSON schema
are unchanged. Disk encoding and writing can still cause UI delays;
this change does not imply a measured live CPU reduction.

### Globe rendering refinements (experimental 0.63.52)

Classic HP/MP circles reuse a bounded cache of their fixed rim and
interior scanline geometry across resource values. Ornate globes
reuse their unscaled surface-wave scanline. Neither changes the fill
steps, font, colours, opacity, or recognition. Resource diagnostics
include cache reuse counts, not estimated memory or measured CPU savings.
If a native alpha surface is retired during presentation, the globe
does not mark that content as successfully presented and will retry
the same reading on a subsequent visible update.

### Vital colour preparation reuse (experimental 0.63.52)

The current HP/MP capture shares lazy signed colour contrasts, standard
threshold masks and paired endpoint comparison between production fill,
opted-in diagnostics and experimental endpoint recovery. A changed bar
needing all three paths prepares its contrasts once, each standard mask
once and the paired endpoint once. Existing exact full-bar caches still
handle repeated captures. The temporary reader is confined to the
current UI-thread decode; it is not stored in persistent caches or passed
to OCR workers. Dark comparison masks remain diagnostic-only. Neither
the thresholds, fill geometry, numeric verification nor capture cadence
changes. Operation-count tests verify reuse; actual CPU benefit requires
a comparable live recording.

### Capture cost attribution (experimental 0.63.52)

Vital scheduler diagnostics now include bounded worker wall-clock and
thread CPU totals, mean durations and maximum wall time by result
category. Successful captures, stale results, covered preflight
rejections and other unavailable results are distinguished. Timings
are collected within the worker and classified when the UI drains its
result; thread creation, queue waiting, UI decoding and OCR are excluded.
The totals overlap the existing vital_capture timer and must not be
added to it. Missing timing records are excluded. These metrics allow
comparison of covered-window preflight cost against successful capture
cost without retaining a new timeline or collecting raw window data.

The capture-local fill reader also reuses each standard profile's
column occupancy and geometry decision when production fill and
diagnostics consume the same mask. Recognition geometry, thresholds,
capture frequency and diagnostic retention are unchanged.

### Stationary chat mask reuse (next experimental build)

Configured chat capture can reuse the committed baseline mask when every
RGB pixel, frame shape, dtype, aligned pitch/phase and ordered palette
matches exactly. The current frame is still captured and validated;
periodic alignment and clipping checks, ordinary overlap decisions,
pending wrapped-message handling and capture revision guards remain
unchanged. A changed frame rebuilds its mask normally. No text hash or
approximate match can trigger reuse. The existing baseline is retained,
rather than storing a new history of frames. Performance diagnostics
include accepted configured capture counts and exact baseline reuse
counts so the benefit can be measured under real gameplay. Moving
backgrounds may prevent reuse, and comparing changed frames adds a
small cost. This is not a change to capture frequency or recognition
authority.

### Chat palette membership efficiency (next experimental build)

Changing configured chat frames use compact static channel lookup tables
for the normal two-to-eight-colour palette and supported capture
tolerances. These tables preserve the exact RGB channel-range membership
tests, then apply any remaining brightness and chroma predicates to
each eligible colour independently. They do not replace nearest-colour
ownership in recognition or alignment. Mixed-palette alignment selects
bright anchor owners directly from the existing nearest-owner map,
including the original tie order and unassigned sentinel.

The bounded table cache holds at most 32 immutable 768-byte channel
tables plus small palette metadata; no captured pixels are cached in it.
Unusual palettes and tolerance inputs retain the previous matcher.
The existing palette diagnostics include cache use counts. Mask parity
tests compare against both the previous union and nearest-owner
reference. Local preprocessing benchmarks are not a measured Windows
gameplay CPU saving; capture cadence and recognition rules are unchanged.

### Dashboard summary reuse (next experimental build)

The live dashboard retains only the last formatted cost summary and
last formatted loot summary. Every displayed scalar, exact elapsed
time, and Decimal formatting policy participates in the corresponding
key. In-place price or quantity corrections invalidate the text without
relying on the identity of the underlying report. The normal widget
update still runs, so a failed display write remains retryable. This
particularly targets repeated paused or unchanged presentation inputs;
changing elapsed time still refreshes the rates normally. There is no
new event-history copy, dashboard refresh throttling, or accounting
change. The benefit in a live session remains to be measured.

### HUD focus preflight and monster model reuse (next experimental build)

An active multi-panel HUD group performs one initial foreground check.
If already unfocused, its panels use their existing hide and input-cleanup
paths without repeating native target queries. A positive preflight never
authorizes display: every visible panel still validates target identity,
geometry and focus before positioning and rechecks focus after showing.
A focus regain during a rejected group poll is deferred until the next
poll. Polling frequency, placement rules and native drag handling remain
unchanged. The performance report counts active group polls and negative
preflights, not individual avoided native calls or visible frames.

The monster context recorder keeps a private, exact snapshot of the
active reward-model inputs, including eligible learned claims, player
level, party and reduced-reward state, and Decimal calculation policy.
It checks those inputs even when a library was edited in place. Only
changed contexts are detached into session history, using the existing
timestamp rules. Reset and restored timelines remain independent of the
cache. The matching model, reward accounting and learned observations
are unchanged. The input key must still scan eligible library entries;
actual net CPU savings depend on the workload.

### Target history foundation (development)

Open History > Target / kill tracker for the new searchable character
and target report. It groups original sessions without double-counting
merged reports. Existing sessions lack recorded target intervals, so
their personal rewards are shown as unattributed. The inventory-style
grid uses neutral placeholders unless you provide explicitly mapped
local item artwork. Live target capture and calibration remain disabled
until prospective evidence establishes safe recognition and attribution.
See [Target tracking foundation](TARGET-TRACKING.md) for the capture
contract, association rules and optional local icon manifest.
