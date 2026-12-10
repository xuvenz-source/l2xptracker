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


## 0.63.57 03:05 evidence and local source validation

Source snapshot `1b751b86d5c2f008bddf44afb0613c006bdc5d2e` supplied as GitHub source ZIP (archive SHA-256 `394e8e4b93d8f6a9460f98f4fa4c6f64402949a996189b1393cfa72feb09ad7a`). Diagnostic bundle SHA-256 `02de5783815c022c87659cd5d7eb92a2469bef8c7ebe3c2e1308274584568dbc`; manifest version 0.63.57, 28 chat crops, 32 target captures, 34 vital observations and 3587 resource samples.

Actual repository replay before these additions: all seven 1622 XP / 82 SP rows (02/03/05/06/08/10/14) already match the 0.63.58 exact XP fallback, including the erroneous accepted 62 SP in row 14. Row 11 359 Adena already matches the Small reader. New exact reusable word variants recover 185 Adena in row 09. Four new paired foreground witnesses recover the cropped 818 XP / 41 SP row 01 and Insignia rows 04/07/12. The 11px XP witness requires the original 14px bottom-edge geometry, and 16px Insignia edge exceptions require the specific reviewed hash pairs. No general clipping repair, no numeric tolerance widening.

Adena observed-pair expansion uses rows 09,11,18–21,27 only: 17 distinct source records, 19 distinct combined pairs, all ten digits have an unambiguous isolated pair after the legacy-label veto. Reserved captures 22–26,28: baseline 0/6, expanded 1/6 (434 in row 26), five abstentions, no wrong candidates. Full-field coverage remains incomplete. Earlier replay generations remain unchanged by the explicit latest mode; the existing live numeric paths remain authoritative.

Local recognition-focused tests: 32 passed, including five new foreground-only tests. All five modified source/test blobs were compared against the locally tested bytes. Full local test discovery had 214 errors caused by missing mss (1654 tests attempted, 16 skipped); do not claim full local platform validation. DNS remains unavailable; use the supplied checkout and authenticated GitHub connector. Windows CI remains required.

Target review: nine visible Kadif Werewolf frames, 23 absent controls; actual 8px masks contain three blank columns between the words, which merge under current gap=4 segmentation. Several strong-mask boundaries erode, including W and terminal f; do not generalize gap or infer erased ink. Target and seven upper-threshold HP numeric misses remain next research tasks.


## 0.63.57 follow-up: aligned target and vital glyph pairs

The prior 66-commit branch passed Windows CI run 48463703179. Local source snapshot plus the previous tested patches is still available; no Git transport or screen-capture dependency installed. Eleven modified/new source, test and bound-label blobs match the locally tested files by Git blob SHA.

Target: the 8px Kadif Werewolf captures have a three-blank-column word gap, and several exact strong-threshold glyphs lose outer columns. Added a separate 8px observed-pair profile with low-mask alignment, internal gaps at most two, word gaps 3–8, nested masks and the full independent-path ambiguity veto. Existing strict target and chat defaults are unchanged. Joined ew is retained as one observed group. The corpus contains 33 distinct source pair records, 27 net new over the previous 18, for 45 total 8px pairs across 17 distinct labels (including joined ew). Baseline frames 551/553 match 2/9; additional frame 560 expands to 3/9, with six reserved visible-name captures abstaining. The fully reviewed profile then adds the remaining six captures' exact variants (14 further pairs), reaching 9/9 in-sample. Do not report that final result as independent evaluation. All modes abstain on 23 absent frames. Original 0.63.56 cohort retains 20/20 correct visible names and 12/12 absence abstentions. No live presence, HP or kill attribution authority. Re-run SHA-bound labels using `python target_replay.py <bundle.zip> docs/evidence/06357-target-labels.json --bundle --native-only`.

Vitals: seven distinct HP current/max observations share one degraded high-threshold digit 3, with the top row absent and identical low/high aligned witness. Added an offline unknown-group hook and same-capture comparison; no known upper label override, no fabricated pixels, one witnessed exception maximum, complete low/high grammar and alignment agreement, unchanged .04 fill gate. Actual new bundle: 250/663, 220/663, 233/663, 595/663, 567/663, 574/663, 545/663 all recovered and fill-compatible. All 18 successful controls across both supplied bundles retain their prior readings and fill compatibility. Four latest missing-fill HP observations still lack live fill authority; no live activation. Run `python vital_observed_pairs.py <bundle.zip>`.

Adena: exposed the latest cohort in the archive replay and aligned-field audit via explicit `--latest` / latest flag, retaining old baseline/temporal reports. `python glyph_pair_replay.py <bundle.zip> docs/evidence/06357-numeric-labels.json --latest`: seven training captures match, reserved 1/6 match, five abstentions and zero wrong candidates; the ten-digit coverage result is not full-field accuracy.

Focused local suite: 148 tests passed, including six new regression tests for staged target cohorts, mutation veto, strict-profile scope, HP fill gate, and latest numeric replay. Full local platform suite remains blocked by missing mss; Windows CI must confirm the new head. No release or live policy changes in this batch.


## 0.63.57 follow-up: numeric pair gaps and dim-band HP comparison

Previous 78-commit branch passed Windows CI run 48465132788. Local source remains available; seven modified/new source and test blobs were matched by Git blob SHA to the locally tested files.

Adena reserved rows 22,23,24,25,28 did not require new character identities or a looser segmentation rule. The isolated run audit identified seven unwitnessed occurrences of just three unique exact pairs (2, 0, 9), each independently known at both thresholds. Added these as a separate reviewed cohort, bringing the combined observed Adena index from 19 to 22 distinct pairs with all ten unambiguous isolated labels. Previous expansion result remains seven training matches and 1/6 reserved matches; fully reviewed mode now matches all 13 labelled fields in-sample. No independent accuracy claim, no automatic training, and no live numeric authority. The gap audit distinguishes unknown shapes, threshold-label conflicts, unwitnessed pairs, witness conflicts and witnessed runs, without labels selecting segmentation. Split/joined glyphs may need full segmentation rather than isolated runs. Run `python glyph_pair_replay.py <bundle.zip> docs/evidence/06357-numeric-labels.json --reviewed` to score all modes and inspect actual gap signatures.

HP missing-fill comparison: all four 0.63.57 missing HP cases have an empty production mask, three identical bottom moderate rows with left run 2:9 and second run 22:end, and three higher relaxed rows supporting the same endpoint. The relaxed bottom rows and darker profiles contain substantial background noise. A new strictly scoped 10x155 dim-band research hypothesis requires those observed bands, nested masks, no higher-band tail, and bounded reviewed endpoint range 33–50 pixels; no numeric ratio selects the geometry. Results: 140/663 -> 33/155, 148/663 -> 35/155, 165/663 -> 39/155, 191/663 -> 45/155, all compatible within the existing .04 gate (maximum absolute difference approximately 0.23 percentage points). The hypothesis abstains on the other 55 observations across 0.63.56 and 0.63.57, including all 18 successful controls. It is intentionally calibrated to these four in-sample observations; no live activation or general dark-colour acceptance. Run `python vital_dim_band_replay.py <bundle.zip>`.

Five new regression tests cover missing-pair classification, old cohort isolation, unsupported geometry and mutation veto, original dim-band masks and detached-tail rejection. Broader local suite: 122 tests passed after excluding one module blocked by missing mss. Full platform CI required; no release or change to live reward authority.


## Shared glyph search and packed-index performance

Prior 87-commit development head passed Windows CI (48466319089). The word and XP numeric readers now share the same full-ink distinct-spelling traversal. Preserve the XP caller's vertically trimmed signatures, numeric-only four-column gaps, seven-digit bound, leading-zero and thousands-separator grammar; the stricter paired reader still counts distinct paths rather than distinct spellings. No corpus labels, colour thresholds, fallback order or reward authority changed. Item descender construction now extends existing packed 9px index keys directly while retaining exact 12px records and all conflicting labels. Observed-pair indexes reuse the same packed normalization after strict input validation, without allocating temporary one-record dictionaries.

New offline `glyph_search_benchmark.py` compares old and new algorithms in one process. Run `python glyph_search_benchmark.py <bundle1.zip> <bundle2.zip> --iterations 60`. Bounds archive and image reads, compares results before timing, alternates method order across five repetitions, emits only aggregate timing, case counts and archive SHA-256. The two supplied bundles provided 47 raw crops and 56 numeric-field threshold observations; 126 existing foreground group masks were used for word search, and two item thresholds for cold descender builds. Final local medians (microseconds per case): numeric fields 42.853 -> 39.003 (~9.0% faster); full XP fallback 161.947 -> 163.081 (~0.7% slower, effectively flat within run variation); word search 9.379 -> 9.449 (~0.7% slower); cold descender build 854.744 -> 26.960 (~96.8% reduction, approximately 31.7x faster). Earlier trial had a modest full XP fallback speedup; no demonstrated reliable end-to-end CPU improvement. A Small reward reverse-index experiment was reverted because it did not improve timings. All benchmark decisions/indexes exactly matched the references; do not interpret timing as gameplay accuracy or whole-application CPU.

Local regression suite: 168 passed, including six new tests and over 6000 numeric recombinations/mutations, exact padding parity, conflict preservation and bounded raw archive reading. All six changed/new source/test blobs matched locally tested Git object hashes. Missing mss still prevents full local application test discovery. No new glyph authority, no release. Latest Windows CI must confirm the final head.


## Row-local recognition routing and fallback cost

Prior 95-commit head passed Windows CI run 48467772133. Reuse completed deterministic Small reward, shared reward and native baseline results within the same immutable capture row. Normal abstentions are retained, exceptions are retryable, and disabled templates still perform the established post-OCR conflict verification. The generated candidate remains an independent comparison; no OCR votes, recognition priority, thresholds, review policy, or cross-frame result caching changed. The calibrated reward hue classification is computed once for the row instead of repeating the same predicates.

Actual pre/post routing replay used all 47 original chat crops from the two supplied archives and recorded OCR strings, with templates both enabled and disabled (94 comparisons). Outputs and ordered OCR request sequences matched in every case. Enabled mode: shared reward glyph scans 44 -> 41, Small scans 41 -> 41, total native/diagnostic baseline scans 46 -> 46, line OCR requests 9 -> 9. Disabled mode: 165 line OCR requests on each side; 64 requests exceeded retained votes and were supplied an empty string on both sides. No fresh OCR or Windows-generated GDI glyphs in this local replay; synthetic targeted regression cases additionally verify actual duplicate Small and native baseline calls are removed, without removing independent OCR votes. These are operation counts, not application CPU measurements.

Exact XP fallback now dispatches only to the compatible padded or reviewed descender-edge reader after the original 17px reader priority. The padded reader requires blank bottom edges at both thresholds; the reviewed edge reader requires occupied bottom edges at both thresholds and 16/17px capture pitch. Mixed edges cannot pass either. 141 original, blank and horizontally reversed crop comparisons preserved the entire (value, diagnostic reader suffix) result. read_mask calls 678 -> 436 (35.7% reduction); local median wall time 101.38 -> 100.97 microseconds/crop across seven alternating-order repetitions, effectively unchanged. No speed or gameplay accuracy claim.

129 focused offline regression tests passed, including seven new tests. Local tracker imports used a temporary mss tripwire that raises on any capture request; not a shipped dependency or a screen-capture substitute. Full test discovery exceeded the local execution limit and has no verified final result. All five modified/new source and test blobs match the locally tested Git blob hashes. Windows CI must confirm the final head; no live glyph authority expansion or release.


## 0.63.57 04:21 UTC prospective evidence

The prior 102-commit development branch passed Windows CI run 48471136568. New bundle SHA-256 `2a92ec8314d378a478c70bd173659d6f05ad52ff55c945c1433d9d6f9b207d22`; version 0.63.57, 32 raw chat crops, 32 target frames, 34 retained vital observations. Six raw chat PNGs (17,25–29) exactly repeat the prior archive. Aggregate diagnostics cover the process lifetime; neither the resource counts nor retained captures constitute independent per-session observations.

Before training on this bundle: exact XP fallback recovered rows 03/11 as 1622 XP and 82 SP; row 02's digits already decode 818 and 41 at both thresholds but three exact context-word shapes were missing (have at 235/245, SP. at 235). Adding only those word variants recovers row 02 via exact_padded with all grammar and digit checks unchanged. Three complete paired witnesses for Insignia rows 01/04/12 and one D Grade Soulshot witness for rows 05–10 recover all nine originally unresolved captures; the latter six share identical normalized low/high foreground hashes, not six novel variants. No additional edge exception or relaxed threshold introduced. Existing accepted Insignia row 17 not added; it repeats an older crop.

Adena prospective comparison: prior fully reviewed numeric mode reads 8/12 fields, no wrong candidates; five are exact prior raw PNG repeats (25–29), so 3/7 previously unseen raw crops match. Add four distinct exact pairs from rows 21/22 (7,3,2,0) only to explicit followup mode, retaining earlier modes. Now 10/12 fields match (5/7 unseen relative to the prior archive, including training); 222 row 24 and 464 row 32 remain reserved novel-variant abstentions. Field recognition is not complete reward authority. Reusable pairs tested by actual captured fields and exact masks; no expected value enters recognition.

Target prospective comparison: prior reviewed profile reads 9/13 Ol Mahum Guerilla, 1/2 Kadif Werewolf; 17/17 absent controls abstain (including bright backgrounds). One new G pair from frame 2246 recovers it plus same-pair frames 2247/2251, yielding 13/15 visible names with 17/17 absent controls and no wrong name candidates. Frames 2254 and 2262 remain reserved novel-variant abstentions. This is a staged in-sample gain, not 13 independent validation successes. The explicit followup mode remains offline.

Vitals: original degraded-high-3 hypothesis recovers two new retained 451/663 HP observations, both fill-compatible. Dim-band hypothesis matches all four retained HP missing-fill observations, including two 183/663 observations at 43/155; 165 and 191 were retained previously. All ten success controls retain baseline reads; all other 30 observations abstain under the dim-band hypothesis. Neither missing-fill nor paired HP experiment has live authority. Six other HP and eight MP history entries decode both thresholds but fail the existing fill gate; four MP missing-fill records remain unresolved by the HP-specific rule.

Resources: 12062 total samples, 7200 retained; 6528.594s observed, mean 8.94% one-core-equivalent, peak 132468736 bytes (126.33 MiB), 86 CPU spikes, 3 delayed samples, no RAM jumps. Process-only CPU excludes Tesseract children. Chat OCR p50 153.021ms (288 calls), vital OCR call p50 135.314ms (155 calls), full vital OCR p50 423.714ms (46 calls). Diagnostic bundle prepare 5431.972ms (one prior completed export) and 5578ms resource sampling delay at 03:05:48 coincide with diagnostic prepare/confirm timing; investigate GUI export path, without inferring exact causal breakdown. Longest 5844ms delay occurred at waiting-for-chat transition; peak CPU sample was idle archive automatic backup. Lifetime aggregate not a direct comparison with shorter earlier windows.

84 focused local tests passed, including four new foreground-only regression tests. Five new/modified code and test blobs match locally tested Git hashes. Current checkout uses temporary capture tripwire for offline tracker imports only; full Windows platform CI still required. No release published.


## Controlled HP provisional integration and reproducible followup replay

Previous 108-commit head passed Windows CI run 48472332333. The aligned HP witness has been extracted to a runtime-safe module shared by the offline replay and experimental vital monitor. Only HP, active experimental Tahoma mode, unresolved baseline and generated candidate, absent exact native pair, present production fill, exact same aligned degraded digit pair, complete numeric grammar and existing .04 fill agreement are eligible. The recovered value is a **provisional text display**, not a native verified result or OCR cache entry. Native and generated priority is preserved; the independent OCR job remains eligible and verified OCR always wins. Signature conflicts and stale frames retain the existing display guards. Provenance is recorded independently of generated-glyph comparisons through latest_provisional_sources and vitals_observed_hp_provisional/agree/disagree counters. Unchanged exact pixels/fill reuse the already bounded per-bar attempt cache. No experimental missing-fill activation, MP extension, new numeric acceptance rule, target-name authority or kill attribution change.

Diagnostic preparation: reuse the mandatory successful session-start Tesseract version query for metadata; later start still validates the runtime and an uncached or changed command still uses the existing query. The manual bundle writer already runs on a worker and remains unchanged. The current exported Tahoma JSON now contains bundle_preparation.stages (metadata, recognition report, chat snapshot, resource snapshot, target snapshot and recognition-report copy durations). These are wall-clock durations for completed snapshot steps, not exclusive CPU or a claim that the 5.43s earlier preparation delay has been fixed. Automatic stop-save remains synchronous to preserve its existing durable-save/error contract. No live Tk object or recorder state moved to the worker.

The latest 04:21 archive is now independently labelled by SHA-256 in docs/evidence/06357-0421-numeric-labels.json and 06357-0421-target-labels.json. Numeric replay `python glyph_pair_replay.py <bundle.zip> docs/evidence/06357-0421-numeric-labels.json --followup` exposes the separately staged latest field and pair-gap modes: reviewed 8/12, followup 10/12, two reserved abstentions (222, 464), zero wrong. Five rows are repeated prior raw PNGs, and the two expansion rows remain training. Target replay `python target_replay.py <bundle.zip> docs/evidence/06357-0421-target-labels.json --bundle --native-only` includes staged followup comparisons and timeline continuity: previous reviewed 10/15, followup 13/15, two reserved abstentions (2254, 2262), all 17 absent-target controls abstain, zero incorrect names. The repeated foreground pairs and training rows are not independent accuracy measurements. Earlier cohort results remain available.

216 focused local tests passed (23 selected test modules, including seven new tests for actual foreground provisional HUD routing, OCR precedence, scope and incompatibility, detached preparation timings and runtime probe reuse). All 15 changed/new code/test/label files were matched to their locally tested Git blob hashes. Local application imports still use a temporary mss tripwire; no actual Windows screen capture, GDI rendering, live Tesseract subprocess or full platform compatibility result is claimed. Final head requires Windows CI and future gameplay testing. No release published.
