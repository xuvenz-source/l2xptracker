# 0.63.58 recognition investigation

This branch extends the existing offline research tools without changing the released
version or live recognition authority. The subsequent supplied final 0.63.56 bundle (2026-12-09 13:40 UTC) provides visually reviewed native foreground evidence. The release version is still unchanged.

## Review workflow

- Target: run the existing target label preparation and replay commands on a
  diagnostic bundle. The native replay now reports observed ink heights at both
  thresholds, raw red geometry and the joint distribution of name layout/bar
  geometry for independently labelled target/no-target/unreadable observations.
  Raw red witnesses deliberately include negative controls; they are not HP or
  presence measurements. The reviewed 10px baseline stays fixed.
- 8px: use TargetGlyphProfile with explicit reviewed labels and group boundaries
  to train a separate exact-height research index. The same native-size crop can
  be read back for training checks; held-out captures are required for validation.
  A successful training check is not evidence of generalization. The separate reviewed_target_glyphs8 index now contains reviewed 8px records; no live target activation.
- XP/SP and Adena: reward_digit_audit.inspect_reward(rgb, kind) exposes each
  numeric field at each exact threshold, even if an earlier context word is
  unknown. Use kind xp or adena. Compare 82 SP and 387 Adena examples to reviewed
  crops and record missing/conflicting digit signatures, not guessed corrections.
- Loot: loot_word_audit.inspect_words(rgb, kind) compares each aligned word to
  exact whole-word and character profiles. Use item or consumable. A partial
  candidate is never a full item, grade, quantity or tracked event.
- Vitals: vital_disagreement_audit.inspect_vital(bar, kind, readings, expected=...)
  compares numeric OCR votes and all existing colour hypotheses. Supply an
  independently reviewed (current, maximum) tuple if available. No candidate
  is selected to match a numeric reading, and no ratio is used to repair digits.

All RGB inputs are native uint8 crops. Use original crop padding, never resized
or JPEG-compressed copies. These functions are local/offline only; no telemetry.

## Verification and release gates

Run python -m unittest discover -s tests -v. The 0.63.58 research tests use
synthetic shapes solely to check isolation and abstention, not game glyph truth.
Before publishing: replay real captures, keep training and held-out cohorts
separate, inspect negative controls and conflicting labels, check Windows CI and
confirm the actual current/maximum values and target frame behavior in game.

## Final 0.63.56 evidence findings

- Five visually confirmed 1,622 XP / 82 SP failures; exact complete mask pairs and reusable 8 variants plus comma grouping added. No OCR-value substitution. Three 82-SP temporal controls are not independent digit identities.
- Row 06 is 387 Adena. Native yellow exact word/digit variants and full witness added; three yellow Bloody Axe Insignia captures require a narrowly bounded, complete-pair descender exception. Five blue D-grade captures (four distinct mask pairs) support the existing exact activation reader.
- Target frames 262–274 train 11 individual label identities and seven additional paired variants; 275–281 later same-name controls and 282–293 absent controls. Independent local mask comparison matched all 20 visible name crops and abstained on all 12 absent crops. Not independent enemy-name coverage. 16 anchored red witnesses, four name-visible empty red bars and 12 absent controls; no kill authority.
- HP: all five retained mismatches agree at both native numerical thresholds, production fill low by 4.01–4.16 percentage points. Paired endpoint agrees within 4 points in all five. MP: eight retained mismatches; three 28/252 samples recover a compatible paired endpoint, five 168/252 samples reject endpoint disagreement. Four missing-fill MP samples decode 46/252 at both thresholds and paired endpoint is 28/155 (18.06%). These are correlated diagnostic observations, not independent truth. Existing endpoint rescue already handles compatible endpoints, so no blanket tolerance increase or new live rescue is warranted. Eight success controls retain seven available endpoints within tolerance and one abstention.
- Foreground-only regression fixtures are checked in; raw screenshots and background pixels remain outside the repository. Local checkout unavailable (DNS failure); Windows CI and real gameplay validation still required.
