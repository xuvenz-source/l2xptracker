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

## Follow-up: endpoint and temporal replay

The preceding 20-commit branch passed Windows tests and portable build (run 48452893442). New offline replay: `python vital_endpoint_replay.py <diagnostic-bundle.zip>`. It reads only the bounded diagnostic JSON member, validates packed-mask size, padding and occupancy, and keeps the production endpoint policy unchanged. The experimental symmetric one-row quorum at each threshold recovers the 101/155 endpoint on the five retained MP 168/252 mismatches (one distinct fill/pair pattern). In the original 25 observations, production endpoint comparison was compatible on 19 and abstained on six; the symmetric comparison was compatible on all 25, including all eight success controls. These are same-recording observations, not independent ground truth; a shared single-row artifact can still fool both thresholds. Do not enable the symmetric policy in the live monitor without independent held-out replay.

Native target replay now also compares confirmation intervals against independently labelled intervals, breaking continuity on skipped IDs, invalid timing, geometry changes and unlabelled captures. Empty red geometry does not terminate a name interval. Name continuity is not kill attribution. Reward audit now exposes the consolidated XP digit/word library, exact grouped XP field and comma ink even when unrelated context is unresolved. New regression tests exercise original packed MP evidence, detached noise, non-nested masks, malformed packing, temporal discontinuities and false target confirmations.

## Glyph-system focused follow-up

Previous 29-commit branch passed Windows CI (48457810067). Shared paired segmentation now optionally constrains every matched group to an actually observed low/high mask pair. Separate threshold indexes retain all competing labels; the full independent-threshold search must also confirm the same unique path. The observed-pair layer is offline only, and the existing live fallback and full-message witnesses remain unchanged.

- 37 baseline native group-pair records: 20 yellow row 02 and 17 blue row 08. 17 additional temporal variants from yellow row 07 and blue rows 10/11. No guessed splits: Ax and ot are retained joined; weak-boundary yellow Ax in row 07 was not learned. 9-row chat records may use the historically calibrated 12-row bottom padding; targets use exact 8/10 heights only.
- Independent local extraction-only comparison, before legacy index collision/path veto: blue rows 12/13 abstained under baseline, both matched after expansion. Yellow reserved row 14 still abstained (four of six words matched). The first source rows are training checks, not general recognition accuracy.
- Original target cohort: fixed 8px source pair records alone matched 1/20 visible-name observations; temporal expansion matched 20/20 and all 12 absent controls abstained in local comparison. The seven reserved later frames all matched; this is one enemy identity, not independent vocabulary coverage.
- Replay original SHA-bound archive using `python glyph_pair_replay.py <bundle.zip> docs/evidence/06356-glyph-pair-labels.json`. The independently reviewed labels bind archive bytes and separate baseline, expansion and reserved controls. Manifest OCR text is not truth. Target replay now includes the two observed-pair modes and their temporal interval comparisons.
- Regression coverage includes crossed but independently known pairs, competing label and path veto, strict bit padding, profile height isolation, source immutability, original reserved blue/target masks and wrong archive digest. Windows CI on new commits must pass before integration. Local checkout DNS is still unavailable; extraction-only comparisons are not full repository tests.


## Observed numeric glyph and segment reuse follow-up

Previous 46-commit branch passed Windows tests and portable build (48459491200). The local environment still cannot resolve GitHub, its API or codeload, or google.com; authenticated GitHub tools work. A source archive uploaded separately is a viable local-checkout workaround.

- Nine numeric pair records from 0.63.56 final bundle: five XP baseline (1, 6, 2, 8 and literal native comma), one SP digit-eight temporal variant, three yellow Adena digits (3, 8, 7). XP and Adena indexes remain independent; nine-row digit baseline can be padded to twelve rows only for XP. The observed pair decoder shares the broad legacy collision/path veto with chat and target glyphs.
- Local extraction-only comparison: all five XP fields matched 1,622 under the fixed baseline; four of five SP fields matched 82; expansion matched five of five SP fields. Three reserved captures (03/05/09) already matched baseline and share the same numeric glyph pairs as row 01. Row 06 reads 387 Adena. These are training/same-recording controls before legacy corpus veto, not full repository recognition results.
- Exact paired numeric fields are now included in reward audits and the SHA-bound glyph replay. Labels contain independent field values and are used only to score output. There is no complete reward authorization from a field match. Coverage summary reports missing digits and existing threshold label conflicts separately.
- Observed and broader ambiguity-veto searches now reuse exact packed segment lookups within a single word, preserving the existing ambiguity rules and avoiding repeat packing; no cross-frame cache or persistent state. New tests cover exact grouped XP, conflicting labels, malformed punctuation and grouping, corpus integrity, independent field scoring, and the segment packing operation count.
- No new live glyph authority or release version change. Full CI and additional independent evidence remain required.
