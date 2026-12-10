# 0.63.58 recognition investigation

This branch extends the existing offline research tools without changing the released
version or live recognition authority. It contains no new real-game glyph labels:
the 0.63.57 diagnostic archive was not available in the development environment.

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
  A successful training check is not evidence of generalization. No new built-in
  target glyphs and no live target activation.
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
