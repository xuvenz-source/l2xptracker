# 0.63.61 workspace consolidation

Five primary destinations: Overview (Dashboard, Progression, Loot & Adena), History (Sessions, Monster history), Library (Monster library), Activity (OCR reviews, Monster reviews, Activity log), Settings (Preferences, Party setup). Existing page and preference keys remain unchanged. Section navigation remembers the most recent child in the current application instance. Settings retains all seven preference pages, grouped into Game, Display and Application. Monster history now embeds in the workspace; selected-session scope comes from Sessions, and locating an original session returns to Sessions. Standalone History still supports its original popup.

## Verification

Test actual Tk navigation, collapsed sidebar, pending OCR review badge, deep links, command search, remembered child and a single embedded Monster History instance. Check narrow-window layouts and both themes on Windows before release. The dedicated artwork installer is still in Monster History until the Library page is implemented.

## Independent consumable verification (0.63.60)

Use a fresh short session and note the exact grade, weapon, starting stack, ending stack, any acquired or transferred shots, and the configured price per activation. A chat activation is not necessarily one inventory unit: weapon consumption can be multiple shots per activation. Establish the actual units-per-activation in the tested setup before comparing. Avoid changes of weapon or shot grade during a controlled sample. Export the current diagnostic bundle, and compare queue rows, recognition decisions, recorded uses, known cost, capture cadence and anonymous transition traces. A loss estimate requires independent ground truth; no synthetic recovery or multiplier should be inferred from visually identical frames.

No new capture/recognition/accounting policy is included in this navigation branch. Keep 0.63.60 experimental until the next evidence has been examined.
