# Chat calibration

In Settings → Tracking, select View / edit bound areas. Draw around the visible system-message panel and use Auto-fit chat, or manually select the text area with complete rows and no scrollbar interference. Check the fitted outline before saving. Keep the game windowed/borderless and chat unobstructed. Rebind after changing game font, scaling or layout.

## Text size and colours

| Size | Line spacing |
| --- | --- |
| Small | 16 px |
| Medium | 17 px |
| Large | 19 px |
| Manual | 10–40 px |

Choose the actual in-game text size or manually set the observed spacing. Use the built-in L2 defaults, distinct colours, or custom hex colours matching your client. Distinct colours aid recognition.

| Message | L2 defaults | Distinct colours |
| --- | --- | --- |
| XP / SP | #B09B79 | #FF00FF |
| Adena | #FFFF00 | #FFFF00 |
| Items | #FFFF00 | #00FF00 |
| Consumables | #B09B79 | #00AAFF |
| Other | #B09B79 | #B09B79 |

Apply chat settings before tracking. Shared colours are distinguished by text; uncertain rows may require review. Experimental native chat recognition (Large / Medium / Small) is off by default. It falls back to OCR when templates are uncertain.

## Troubleshooting

If the game is covered, minimised or resized, visible-pixel capture cannot read it safely. Check bound areas, text spacing and colours, then compare short-session totals against the game. Reviews correct uncertainty; no method can reconstruct messages that scrolled past unseen. Settings → Advanced provides optional OCR evidence and local diagnostics. Remove sensitive player names before sharing.

Large-text slash recovery: for exact magenta personal XP/SP and yellow personal Adena, a failed OCR amount containing a slash can be checked against verified full-line glyphs at two thresholds and isolated digits-only OCR. The XP/SP fallback never overrides a conflicting valid number. A standalone slash in the Adena amount is also eligible for verification. This is not global slash replacement and does not expand support to Medium glyphs. Unverified fields remain in review.

## Character level and experience percentage

The fixed-size character status font is independent of chat text size. Prefer Auto-fit player for the entire compact frame. For manual binding, select only the level badge and XP percentage (including decimal and percent sign), excluding the name, HP and MP. Saving bound areas now checks the selected fields against the captured image and reports their readings in Settings → Player status. Live automatic readings still require confirmation and reject conflicting valid numbers. Low-confidence fields are not guessed. The status reader uses alternate thresholds, contrast and scaling if the normal two passes cannot agree.

### Native status digit recogniser (initial coverage)

Character level and XP percentage now attempt exact native pixel matches at two brightness thresholds before OCR. The separate level badge library initially contains 0 and 2. The white status font contains 0, 1, 4, 5, 7, 8, decimal point and percent sign; 5, 7 and 8 are sourced from HP/MP glyphs and still need independent XP-bar examples. Missing digits, changed geometry, additional UI content and ambiguous matches fall back to the existing status OCR. The existing live-reading confirmation rules remain in place. Chat OCR is unchanged. Additional verified native-size screenshots are needed to extend coverage; no automatic template learning from uncertain OCR.

The supplied Character Status window adds verified XP-bar 2 and 6 and a second 5 mask; MP supplies 9. The white bar library now contains nine digits (3 missing), decimal and percent. The gold text in the detailed stats and the level badge remain separate fonts. No raw full-window screenshot is retained.

### Medium consumable text

The observed OCR aliases `Use Soulshot: No Grads,` and `Use Soulshot: Ne Grace,` can now be recovered as the canonical No Grade Soulshot activation when at least two complete readings agree and the message has the dedicated #00AAFF consumable colour. Other grades, Spiritshots, conflicting valid messages, shared colours and single uncertain readings are not automatically corrected. This is a targeted text recovery rule, not a complete Medium glyph library. Existing reviews are not rewritten.

## Native chat recognition (v0.55 experimental)

Settings → Tracking → Native chat recognition enables the existing Large numeric path and new native-size profiles for Large, Medium and Small. It remains opt-in, using the existing preference. Restart the session after changing it. The new profiles recognise personal XP/SP, obtained Adena and No Grade Soulshot using the distinct magenta, yellow and blue palette. Digits must match exact shapes at both thresholds; fixed reward words allow at most two changed bits and Soulshot words require exact shapes. Unknown digits, conflicting shapes, unsupported messages, shared colours and clipped rows fall back to OCR. Spiritshots and arbitrary item names are not yet supported. Only labelled system-message masks are retained, never world chat or screenshots. In a development check, 15 of 22 rows from four separate screenshots matched and seven abstained; no wrong values were observed. Thresholds were selected on this small sample, so this is not an independent accuracy benchmark or live capture test.

## Auto-fit chat binding

Draw a rough rectangle enclosing the entire **system-message panel**, including its frame and scrollbar, but not the separate world/general chat panel. With at least three contiguous visible messages and the correct configured chat size and colours, click Auto-fit chat in the binding editor. It measures the actual row spacing and removes excess bottom margin while preserving the selected width and top. Check the preview includes the entire final message, then save. If detection is uncertain, the rectangle is unchanged; select a smaller region or adjust manually. The fitted geometry stays fixed during capture; changing chat size, panel position or size may require rebinding. No full-window capture beyond the existing binding workflow, dynamic cropping, new preferences or saved-data migration is introduced.

### Additional OCR recovery (v0.55.2)

The dedicated blue No Grade Soulshot fallback also recognizes observed `Ni Grade`, `Ho Grade`, `Wo Grade`, and `Heo Grade` aliases. `Ao Grade` may contribute a vote only when another reading supports No Grade; Ao alone is ambiguous with A Grade. Conflicting valid grades and shot types remain rejected. The item-colour fallback resolves exactly two complete `Recipe: Blue Diamond Necklace` readings with one `Recipe: Blue Ciamond Necklace` reading, personal acquisition only, no conflicting quantity or other name. This is not general fuzzy item matching. Saved reviews are not automatically rewritten; the native chat templates remain unchanged.

### Small Soulshot full-line recovery (v0.55.3)

A dedicated exact 9 × 135 pixel No Grade Soulshot signature at blue thresholds 230 and 250 is used after ordinary OCR cannot agree, only for the distinct #00AAFF consumable colour. Both complete masks must match; any parsed conflicting event blocks this recovery. It works even if experimental native recognition is disabled. Large/Medium OCR paths are unchanged. Four rows in one screenshot supplied the masks; 10 of 13 rows from the other four supplied Small screenshots matched both thresholds, with three abstentions. This is a development check, not a live accuracy estimate. No actual other-grade samples were available for negative validation.

Small Soulshot OCR fallback (v0.55.4): `Wis Grade` is an additional weak alias, accepted only with a stronger complete No Grade-like reading such as `Wo Grade`. Damaged prefixes such as `Lise` do not contribute a vote. Weak aliases alone and conflicting valid grades or shot types remain uncounted. The exact pixel templates are unchanged.

## Auto-fit compact player frame (v0.55.5)

In Settings → Player status, choose Select player frame, draw around the whole compact player frame (level/name, HP, MP and XP), then click Auto-fit player. The detector uses the red HP and blue MP bars to locate the native level badge and percentage. Both candidate crops must be readable by the existing status recogniser before either replaces its draft binding. Check the displayed values and outlines, then save. The two standard digit regions and (since v0.56) verified compact-frame/bar geometry are persisted. Manual field binding remains available. This version is calibrated to the supplied native compact frame; other layouts/scaling, nearly empty bars or clipped/obscured frames may need manual selection. The detailed Character Status window is not supported by this auto-fit.

## HP / MP tracking foundation (v0.56)

Rebind using Select player frame → Auto-fit player after updating. The compact frame and bar geometry are now saved in addition to the original level/XP rectangles. The frame remains protected from overlay placement. During an unpaused live session, HP/MP bar fill is sampled about every 250 ms (subject to UI polling and capture latency), with separate slower numeric OCR. Two matching numeric readings must agree with the measured fill. Exact values expire when stale or the fill changes; a `~` percentage is approximate and an em dash means unavailable. Empty or heavily obscured bars may be unavailable. Enable Show HP/MP in the main HUD gear, then choose Health (HP) and Mana (MP) under its own Visible widgets. The panel is off by default on new installations. Older digit-only bindings still work but have no HP/MP data. No health/mana event history or automated gameplay is added. Animated orbs are deferred until this foundation is validated.

### Independent HP/MP HUD (v0.56.3)
HP and MP now belong to their own native overlay. Use Main HUD gear → Show HP/MP or the HUD settings page. Previously enabled HP/MP widgets migrate automatically; new installations keep it hidden until enabled. Its own gear controls the two values, row arrangement and frame binding. Unlock and drag to reposition; its position persists separately. Hide/show does not change tracking or other panels. Vital readings update up to four times per second. The optional first globe style is available from v0.57.

### HP/MP display modes and globes (v0.57)

HP/MP HUD gear → Display style offers Numbers (default) or Globes. HP text and MP text independently offer Value, Percent or Both (default). Exact values are never replaced by percentages in Value mode. Both reserves the value slot with a dash while numeric OCR is unavailable (e.g. `— - ~31%`). Percent uses verified numeric percentage when available, otherwise the estimated bar fill with a ~ marker. The globe uses fresh measured fill, not the formatted text, and unavailable fill is grey rather than interpreted as zero. Both globes share the existing movable panel, row arrangement, font size and opacity. This is a first static circular fill design with live updates, not animated liquid or independent per-globe placement. Capture and verification rules are unchanged.

### Independent transparent globes and numeric OCR (v0.58)

Globes mode hides the rectangular HP/MP panel and shows individual click-through health and mana globes. Main HUD gear → HP/MP and globe settings provides separate Move and Resize commands. Sizes (80–240 px) and positions persist separately. From v0.59.1, Move shows a temporary drag bar above the selected globe; drag it and click its padlock to save and hide the bar. Shift placement is no longer used for globes. Numbers remain a separate conventional panel. Numeric OCR now uses independent bounded workers and alternate luminance masks; a verified pair can survive a static bar calibration offset but is rejected when the measured fill moves or the reading expires. No values are derived from guessed maxima. Live Windows validation is required, especially for layered colour-key transparency and OCR under varying backgrounds.

### Ornate glass globes (v0.59)

Globes now use an original supersampled bronze frame, dark glass cavity, curved red/blue liquid surface, specular highlight and per-pixel alpha via UpdateLayeredWindow. Both text mode places the percentage above the exact value; Value and Percent use a single centered line. Settings preview renders the same art. No image assets or font files are bundled; the renderer uses the installed Windows Segoe UI font with a Pillow fallback. Existing independent positions, sizes (80–240 px), opacity, click-through behaviour and OCR rules are retained. Liquid curvature is static, not animated. Windows visual validation is required.

### Responsive HP/MP numbers (v0.59.2)

The numeric reader now schedules changed digit masks after a minimum 350 ms interval rather than a fixed two-second delay; an unchanged unsuccessful input retries after 750 ms. One worker per resource remains bounded. A 96-entry per-resource in-memory cache reuses previously verified values only for identical OCR inputs and compatible current fill. Weak masks require identical raw digit crops. Fresh captured pixels, not the age of the previous OCR result, determine whether a cached number is displayed. Cache clears on capture loss and binding/session/pause changes. The original three-pass consensus and extra fallback masks remain intact. Unknown readings remain unavailable, not inferred. New values still depend on OCR processing time; live performance needs validation.

### Native HP/MP digit recognition (v0.60)

The compact-frame HP/MP reader now attempts native pixels first, using exact 140/175 luminance glyph masks, the existing status-font digit library, and a newly extracted slash and digit 3. The two complete current/max readings must agree, share the native baseline/spacing and be compatible with measured bar fill. A successful native read bypasses even an in-flight OCR worker and updates at the existing capture cadence. Unknown or clipped glyphs, conflicting masks and invalid fractions use the previous cache/OCR fallback. Six numerical crops from three supplied compact-frame screenshots are regression fixtures (five distinct value pairs); 2, 3 and 6 are drawn from the same font in XP status samples, not independently validated in HP/MP. This is not an independent gameplay accuracy benchmark. No new data capture, setting, font assets or saved templates are required.

### Unified Tahoma recognition library (v0.60.1)

Verified glyphs are now shared via `font_library.py`. Fixed status and level badge retain their distinct masks; Large, Medium and Small chat retain their original size/colour/threshold-specific libraries. The existing word and full-message verification, native HP/MP and legacy OCR paths remain unchanged. The new offline `calibrate_tahoma.py` tool compares locally installed Tahoma regular and bold (8–24 pixels by default) at six coverage thresholds against the verified game glyph inventory. Run `python calibrate_tahoma.py` in the source checkout on Windows, or set `--font-dir` to the directory containing locally installed Tahoma files. It generates printable non-space ASCII candidates in memory, reports exact and same-dimension matches by profile and does not export fonts, glyph files or modify live recognition. The client labels Tahoma10 and Tahoma20 are not assumed to equal measured pixel sizes. Candidate matches must be checked against independent game samples before promotion. Windows CI reports the calibration if Tahoma is installed; missing fonts do not block the release. No new dependencies.

### Experimental Tahoma candidate activation (v0.61.2)

Texture calibration run 46169022054 evaluated 31,104 sampling/threshold combinations. Medium chat: Regular monochrome 32→13 px, box filter, phase (0.5,0), threshold 140; 92.28% average glyph agreement, 2/6 exact. Large: Regular default 32→17 px, box, phase (0.5,0), threshold 210; 74.29%, 1/10 exact. Small: Regular monochrome 16→12 px, bilinear, phase (0.5,0.5), threshold 112; 79.51%, 2/6 exact. Fixed status: tied unscaled Regular monochrome 11 px, nearest, phase (0,0), threshold 80; 63.97%, 3/13 exact. Level badge candidate is recorded but not used for live recognition. None of the top candidates exactly reproduced complete training or held-out words. The experimental build generates digit candidates locally through Windows GDI. Verified HP/MP masks take priority, two threshold reads and fill must agree; provisional candidates display with ~ while verified OCR continues, and never enter the verified cache or exact readings. Chat comparisons require existing verified word masks and do not affect totals or review decisions. Local aggregate counters are logged every 100 observations, never raw values or screenshots. No Stable changes, no font distribution. Missing fonts fall back safely.

In v0.61.3, the player HUD uses provisional monitor text in the selected Value/Percent/Both mode, and comparison counters distinguish existing native matches from genuinely new generated matches.

### Experimental recognition replay and diagnostics (v0.61.4)

Windows Experimental CI now replays existing labelled HP/MP and chat fixtures, including blank/clipped/incompatible-fill negative controls, and exports baseline/candidate/combined outcome counts and median CPU processing times. This is a small regression benchmark, not independent gameplay accuracy. Settings → Tracking provides a persisted switch for generated Tahoma candidates; Settings → Advanced exports only aggregate counts and profile metadata. HP/MP native recognition reuses the most recent result only while the exact luminance crop, fraction, shape and experimental enable state match. Capture invalidation clears this reuse. Existing OCR verification and reward policies remain unchanged.

Rows labelled as unmatched by the legacy recogniser are reported as unlabelled outcomes, not false positives. Only deliberately constructed negative controls are treated as known rejects.

### Experimental maintenance (v0.61.5)

Run 46198867647 passed 471 tests (one skipped). The small replay showed zero new correct generated matches. No templates are promoted. Per-digit evidence distinguishes exact, different, unvalidated, missing and conflicting shapes; candidates conflicting with known shapes are excluded. Eight supersampled globe liquid layers are cached separately from text and copied before drawing. CI reports median CPU render times. A full-package channel downgrade and rollback is exercised with simulated download and launch. Exact-commit prerelease reruns may exit successfully without overwriting published files; different commits require new version numbers. Live game validation remains outstanding.

### Experimental maintenance v0.61.7

The v0.61.6 CI run 46202083413 passed 481 tests, one skipped. Globe CPU render medians at fixed fill and changing text were 12.231→1.942 ms (80 px), 27.767→3.862 ms (120 px), 113.409→11.371 ms (240 px). History table totals now scan each original once, aggregate deduplicated references, and calculate detail reports only for the selected session (one cached detail per refresh). No schema changes. Diagnostic UI actions live in a separate module; process-local performance counters retain at most 256 timings per operation and peak chat queue batch depth. Experimental Tahoma collision checks reuse cached shape evidence. CI adds a synthetic history equivalence and timing benchmark. None of these timings establishes live game accuracy or overall frame rate.

### Experimental reliability v0.61.8

The v0.61.7 run 46204980270 passed 484 tests (one skipped). Synthetic history summary computation improved from 54.21 to 6.17 ms with equivalent table values. The reported personal `You heave obtained 111 Adena` word-level typo is now recognised only when the complete currency sentence has an intact numeric field; conflicting values such as 126/128 remain in review, and 321/721 XP disagreement still preserves only agreed SP. Review approvals validate partial event indices and timestamps before modifying totals. Conflicting HP/MP OCR signatures remain quarantined, without redundant retries or provisional display, until cache eviction or capture/session reset. Different pixels can still be recognised normally. The new string-level regressions do not establish screenshot ground truth. Stable unchanged.

### Experimental responsiveness v0.61.9

CI run 46206473660 passed 489 tests (one skipped) and published v0.61.8. UI inbox processing now consumes at most 128 FIFO messages per tick, retaining unprocessed messages and completion markers in order. Review filters rebuild once per consumed batch rather than once per uncertain reward; the existing total refresh and session checkpoint policies remain unchanged. Single OCR batches avoid a redundant NumPy copy. Performance reports now include UI tick timings, observed inbox peak, observed OCR queue peak, dropped queue batches/rows and processed UI message count. Drop counts describe only explicit full-queue events, not all possible missed game messages. This bounds message count, not worst-case wall-clock time; live responsiveness remains to be measured. No change to recognition votes or database format.
