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
- **Monster Library:** import and verify monster level, base XP/SP and drop table; select active monsters and optionally a default, then Apply selection. Exact unique reward signatures take priority when enabled under normal solo/full-stamina conditions. Otherwise positive personal rewards may use the default even in a party. Defaults are assumptions, not verified identities. Choose No default to disable. Changes apply to future captured rewards; Reviews can bulk-assign existing unidentified kills with confirmation. Manual corrections are preserved. Drop waits are statistical averages, not countdowns or guarantees.
- **Party:** enter teammates, save/load presets and apply the roster. Roster changes during a live session create new tracking periods; previous rewards remain attributed to their original context. Equal-share Adena estimates are not observed rewards.
- **Session History:** create sections/folders, drag sessions to organise or merge, rename and export. Merged reports count original sessions once. Folder deletion preserves contents; report deletion preserves originals. Open an original for corrections or price edits.
- **Reviews:** approve or dismiss uncertain OCR; previously counted partial XP/SP is locked. Monster identification reviews support bulk assignments and explicit signature learning only for verified normal rewards.
- **Activity Log:** accepted and ignored lines and recognition warnings.

Press Ctrl+K for quick navigation to pages and common settings.

## Floating HUDs

The compact main HUD contains Pause/Resume, Reset, lock and gear. Its cog includes tracker visibility. XP/SP, Adena/Loot and optional HP/MP panels each have a toolbar and scoped settings. Hiding a panel does not pause tracking.

Double-click a padlock to unlock, drag the body and click the padlock to lock. Move panels away from chat and calibrated status regions. Settings → HUD controls global visibility, opacity, font size, widget order, presets and layout. Each tracker gear offers its own rows and visible widgets. Net Adena/hr subtracts known consumable costs; an asterisk indicates unpriced uses.

For HP/MP, use Settings → Player status → Select player frame, draw around the compact frame and choose Auto-fit player. Save the verified regions, then enable Show HP/MP in the main HUD gear. A `~` value is an estimated bar percentage; a dash means unavailable. The separate HP/MP HUD has its own position, visible widgets and row arrangement. Choose Numbers or Globes in the HP/MP gear → Display style; HP text and MP text independently offer Value, Percent or Both (default). Globes are independent transparent overlays with text inside each circle. Use Main HUD gear → HP/MP and globe settings to move or resize either globe (80–240 px). Drag the temporary bar above the globe in game, then click its padlock to save and hide the bar. A missing exact value stays a dash; estimated percentages keep their ~ marker. No animated liquid effects yet.

## Updates and support

The portable updater checks on startup and every 30 minutes, installs published stable releases while idle by default and restarts the app. Disable automatic installation or adjust backup retention in Settings → Updates. Compatible versions use verified direct deltas; a full ZIP is the fallback. Do not launch the bundled helper manually.

Preferences and history are stored separately from the installation. Settings → Advanced includes diagnostic-folder access and optional OCR evidence collection. Nothing is uploaded automatically. Review exported evidence for private names before sharing.

This tool estimates performance from visible messages; OCR, non-kill XP, shared damage, reward changes and missed messages affect accuracy. Test against in-game totals with staff permission before relying on results.


Update channels: Stable is the default. Settings → Updates → Experimental opts into prerelease builds. Return to Dashboard to confirm a channel switch. Switch back to Stable the same way. Channel changes download a verified full package and keep an installation backup; session history and settings remain separate. Experimental releases may contain bugs or inaccurate tracking. No automatic telemetry.


## Session history protection

In Settings → Advanced, use Session history protection to create a local snapshot, open the backup directory, inspect backup health and disk usage, or restore a backup.

The tracker attempts a daily backup while running (UTC calendar day). It retains up to seven healthy routine snapshots; damaged snapshots are preserved separately from that count. Health checks are read-only and report SQLite integrity and the presence of the session table, not a guarantee of successful restoration.

Before restoring, restart the tracker and do not open or start a session. Select a backup and confirm replacement. Restoration does not merge newer sessions. A recovery snapshot of current history is saved in the sibling session-recovery directory before replacement. Reopen the tracker after successful restoration.

Backups remain on the local disk. Copy important snapshots to another trusted storage device to protect against disk failure. Do not share snapshots containing private session information.


## Workspace layouts

In Settings → Appearance, choose Prestige for sidebar navigation or Classic for compact notebook tabs. Light mode is independent of the layout. Both preferences are saved locally; changing either does not reset the current session.
