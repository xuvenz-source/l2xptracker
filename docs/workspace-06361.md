# 0.63.61 workspace consolidation

Five primary destinations: Overview (Dashboard, Progression, Loot & Adena), History (Sessions, Monster history), Library (Monster library, Item artwork), Activity (OCR reviews, Monster reviews, Activity log), Settings (Preferences, Party setup). Existing page and preference keys remain unchanged. Section navigation remembers the most recent child in the current application instance. Settings retains all seven preference pages, grouped into Game, Display and Application. Monster history now embeds in the workspace; selected-session scope comes from Sessions, and locating an original session returns to Sessions. Standalone History still supports its original popup.

## Verification

Test actual Tk navigation, collapsed sidebar, pending OCR review badge, deep links, command search, remembered child and a single embedded Monster History instance. Check narrow-window layouts and both themes on Windows before release. The artwork installer now lives in Library → Item artwork. Embedded Monster History links there, and successful installation refreshes both existing inventory views. Standalone history retains its local installer.

## Independent consumable verification (0.63.60)

Use a fresh short session and note the exact grade, weapon, starting stack, ending stack, any acquired or transferred shots, and the configured price per activation. A chat activation is not necessarily one inventory unit: weapon consumption can be multiple shots per activation. Establish the actual units-per-activation in the tested setup before comparing. Avoid changes of weapon or shot grade during a controlled sample. Export the current diagnostic bundle, and compare queue rows, recognition decisions, recorded uses, known cost, capture cadence and anonymous transition traces. A loss estimate requires independent ground truth; no synthetic recovery or multiplier should be inferred from visually identical frames.

No new capture or recognition policy is included in this navigation branch. Cost-entry dialogs accept a total per activation or an explicit expression (e.g. 8 x 2); stored prices remain combined Adena per activation and old sessions are unchanged. A selected session cost edit still applies to every recorded activation of the selected consumable in that session; a weapon change with different consumption needs a separate session until time-scoped equipment rates are implemented. Keep 0.63.60 experimental until the next evidence has been examined.

## History and inventory cleanup

Ten history actions now occupy two contextual menus (Organise and Session actions), with selection-aware availability and existing archive protections unchanged. The selected-entry count is visible. Both inventory views fit their column count to the canvas width and reposition already-created tiles rather than decode icons on every resize. Detailed and compact layouts keep the same page size, item order, and quantities. Actual Windows layout and DPI verification remains necessary.

## Shared visual hierarchy

Main dashboard, progression, loot, activity, settings, session history, monster history and artwork use a shared title/help/action header with a consistent divider. Contextual navigation and the settings index use dedicated selected styles rather than gold primary-action buttons. Chat palette controls reflow based on measured requested cell width without recreating inputs or changing settings; longer monster-history and artwork explanations wrap to the allocated width. No capture logic changes. Small-window, Windows DPI and both-theme visual verification remain required.

## Reusable price library

Library → Prices & valuations offers searchable defaults with add/edit/remove operations. Item estimates are per physical item; consumable costs are per observed activation, with explicit multiplication accepted at entry. Writes use existing preference storage, update the in-memory default map only after successful persistence, and do not touch current or archived session snapshots. The Loot & Adena page retains session-specific edits and links to Library for defaults. No market-price feed or weapon-specific time intervals are implied.

## HUD configuration organization

Group controls by general appearance, visible panels, panel layout, health/mana appearance, session controls, widgets/presets, and preview. Existing per-panel row overrides are accessible from Settings as well as the in-game menu, sharing the same variables and persistence. Widget rows and preset buttons reflow using measured control widths; reflow does not write preferences, change widget order, or rebuild controls. The preview is explicitly labelled as sample data. Recognition and HUD runtime geometry remain unchanged. Windows verification is outstanding; a previous mapped-label wrap test failed and now initializes wrapping on Map and Configure with an updated geometry test.

## Dashboard, Monster Library and Party Setup

Dashboard shows the timer, net Adena/hour and kills/hour in its session panel by default; an explicit disclosure reveals exact XP/SP/Adena/loot totals and gross rates, which still update using the same variables. Monster Library uses shared headers and a selection-aware Farming roster menu, while its existing draft/apply safeguards and default monster selector stay intact. Party Setup separates detected loot recipients and configured roster into labelled panels and provides horizontal scrolling for narrow recipient tables. The optional roster remains eleven editable slots; no auto-party membership or accounting changes. Test small Windows windows and both themes before publication.

## Review workspace and keyboard access

OCR and Monster reviews share the workspace header, use Activity's existing secondary navigation, and retain original correction/assignment guards. The no-session Monster Reviews page now links directly to saved sessions. Alt+1 through Alt+5 switch Overview, History, Library, Activity and Settings in sidebar order; shortcuts are ignored during updates and region selection. Ctrl+K also searches primary section names. No new review accounting or recognition rules.

## Release verification checklist

Before experimental publication, verify the exact candidate Windows tests and portable package. Check both Prestige and Classic in light/dark modes, expanded/collapsed sidebar, narrow 1040×660 and normal 1320×840 windows, and Windows scaling at 100%, 125%, 150%. Exercise lazy page creation, session selection and Monster History return navigation, menu actions, price snapshot isolation, icon installation and inventory refresh, HUD controls/preview, keyboard navigation and focus after section changes. Compare the existing experimental build's consumable diagnostics with independent observed activation counts before changing capture policy. UI work alone does not fix missed messages. Do not publish or change version until explicitly authorized.

## Navigation and library refinements

Quick navigation now provides keyboard instructions, result counts, no-match feedback, scrollable results and busy-state guards at command execution. Price defaults retain the existing table when the filtered projection is unchanged, select the actual clicked row for editing, and reveal a newly saved price if it would otherwise be hidden by the current filter. Monster History search fields reflow using measured control widths; clearing search preserves grouping, attribution, sort and session scope. Empty results explicitly identify possible filter/scope causes. New regression tests cover these changes. Verify mapped Windows geometry, keyboard focus, narrow layouts and the complete test suite before publication; no tracking or archive semantics changed.

## Responsive page headers and session navigation

Shared page headers keep title and actions on one line when their measured requested widths fit, and move the existing action frame beneath the title otherwise. No controls are rebuilt. Monster History indicates the active sort column/direction and exposes Locate selected session, including Enter support; blank-list double clicks, invalid selection indices and update/capture-selection state do not trigger navigation. The prior candidate 70546fd passed Windows tests and portable build (run 2130); these new changes require their own CI and visual verification.

## Dashboard readability and History refresh polish

Dashboard metric cards can stack in one column below 330 px of available content width. The net-rate asterisk now has an explicit explanation, and Recent loot documents its existing 256-event lookback. History avoids replacing unchanged summary text (preserving reading position and selection), restores read-only state even on write failure, cleans up the summary trace and scheduled callback on destruction, and synchronises action availability immediately after rendering filtered rows. No change to underlying totals, historical data or recognition. New tests cover narrow metric layout and summary rendering, retry and teardown.

## Settings readability and regression consolidation

Settings explanations in Capture & tracking, Chat recognition, Theme, Updates and Diagnostics & data use allocated-width wrapping rather than fixed text widths. Quick navigation indexes visible settings captions alongside legacy names, retaining existing deep links. Windows run 2140 completed 2,595 tests (2,592 passed, two skipped, one error); the measured responsive-header regression passed, while an older History performance fixture lacked the new selection-count control. Initialise the fixture with that control and assert duplicate references to one original session remain a single selection. Full rerun and visual verification still required before release.

## Compact settings navigation

Windows CI and portable build succeeded for candidate d584db1 (run 2144). Settings now switches between the grouped index and a labelled compact section selector using measured index width and a reserved content area. Both representations share existing preference page keys and state, and the current selection synchronises on deep links or picker changes. No preference values are written by layout changes. Unknown section keys, update-busy state and active capture selection do not trigger deep links. Added unit tests and extended the Tk integration test; verify automatic width transitions, keyboard focus and both themes on the new candidate before release.

## Keyboard access and adaptive preference forms

HUD widget ordering now retains rows and their controls by widget key. Arrow and drag commands resolve the current index, so repeated moves and preset changes do not destroy focus or use stale positions. Resizing still only changes geometry; actual moves use the existing HUD persistence path. Shared responsive fields switch between side-by-side labels and stacked controls according to measured requested widths, and are used for HUD layout, HP/MP appearance, update channel and backup retention. Primary navigation and Settings index support Up/Down and Home/End; secondary navigation supports Left/Right and Home/End. These keys move focus, while standard button activation opens the selected destination. The command palette restores a still-visible prior focus on dismissal when safe, and removes its query trace and retained window references when destroyed. Six new tests include real mapped Tk geometry, stable row identities, key-based drag, traversal and focus restoration. Recheck keyboard traversal, repeated HUD moves, presets, preferences, and theme/DPI layouts on the exact final Windows candidate. No capture, recognition, archive or cost changes in this batch.

## Diagnostic presentation and release consolidation

Candidate 3e7054b passed Windows CI (run 2158: 2,604 tests, two skipped, no failures) and the portable build. Diagnostic collection, export and file management now have separate visual sections while retaining one collection preference and one export. Export range is responsive, invalid values do not silently export the full collection, and the export button reflects the existing diagnostic worker busy state. Status wraps below the button. File actions stack on narrow layouts. Consumable transition trace schema 3 separates bounded eligibility probes from retained samples; no live recognition or counting changes. New regression tests cover range validation, worker completion, and probe sampling. Candidate version remains 0.63.60 until explicit release authorization; previous portable CI is smoke validation, not the 0.63.61 release package. Once authorized, bump version and include the branch in version-availability and real incremental-reconstruction gates, then verify the exact candidate before merge/publication. No release is authorized by this development batch.

## Library lifecycle and selection stabilisation

Candidate 4c63105 passed Windows CI and portable smoke build (run 2164). Price-table rebuilds restore selection and focus by canonical item name rather than old row index. Artwork installation establishes a completion callback before starting filesystem work, prevents duplicate operations after the file picker returns, disables install/refresh during work, and distinguishes installation failure from post-install view refresh failure. The existing heartbeat recovers a failed completion-poll schedule without restarting the installer. Application close and update installation are deferred while artwork installation is active. Added eight regressions for selection, installer startup/failure/completion, recovery and lifecycle guards. The standalone legacy icon installer is unchanged. Verify the final candidate, including manual artwork pack install and switching to Dashboard before an update; no version or publication change.
