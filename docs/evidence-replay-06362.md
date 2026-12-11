# 0.63.62 development — evidence replay

Base: published 0.63.61 Experimental (c6cf45c). No live capture, glyph authorization, accounting or published release changes.

## Consumable diagnostic audit

Run from the source checkout with Python 3.12:

    python audit_consumable_bundle.py first.zip second.zip

Each full diagnostic bundle is analyzed independently. Output is fixed-field JSON with archive SHA-256, flow counters, observed recognition outcomes, capture cadence buckets, continuity exclusions, retained transition summaries and edge-probe comparisons. Missing counters appear as null; zero means recorded zero. Older supported flow/trace schemas retain their available counters. Malformed or ambiguous report input fails with a redacted error and nonzero exit status. No images are opened or extracted; private chat text and arbitrary metadata are omitted. Raw evidence remains local.

Do not add counts across exports unless independent collection boundaries are established. A full export and a recent snapshot are not interchangeable. Retained transition samples are bounded and biased by sampling eligibility, not a frame census. A different highest Dice shift after trimming is only a shadow result, not evidence of missing uses or proof of a valid correction. No recall or physical-unit consumption estimate is produced.

## Controlled gameplay evidence

Record weapon, grade, known units consumed per activation, starting and ending stack, acquisitions and non-use removals. Keep weapon and chat settings fixed during the sample. Record tracker activation count separately from Adena cost. Capture a full diagnostic bundle and note whether damage lines were enabled, how many complete chat rows were visible, and any pauses or rebinds. Where possible compare two separate controlled sessions with damage lines on/off, keeping other conditions fixed. A blue colour row is not necessarily a verified activation. Independently observed consumption is needed before modifying live overlap or recognition rules.

## Verification

Seven new regressions cover current and legacy counters, missing values, tied shadow candidates, inconsistent totals, nonfinite scores, archive digest and duplicate/invalid JSON handling. Windows CI and real 0.63.61 evidence remain required. Developer-only script; no runtime import from the tracker.

## Native glyph coverage summary

`python reviewed_native_audit.py BUNDLE.zip --labels LABELS.json` now includes `glyph_coverage`: capture geometry coverage by independently labelled personal reward type; and fixed token-failure cohorts for XP, Adena, green items, yellow items and blue consumables. Each reports audited rows, unavailable rows, failed-token rows, total failed tokens and closed categories for strict failure reason, role and low/high threshold state and relation. An empty failure list is an observed audit without failed tokens; a missing audit is unavailable. Item colour profile cohorts overlap and must not be added together. This is offline prioritisation, not a new recognizer or a production authorization. Two new tests exercise missing geometry, threshold ambiguity, distinct colour profiles and fixed-field redaction. No additional live processing.

## History session list layout regression

0.63.61 screenshot shows an embedded History session tree reduced to its heading and part of one row while the detail area occupies most of the height. Give each pane a bounded requested height independent of its content, explicitly allocate 60% of available height to sessions initially, reserve visible rows at compact sizes and retain the user's sash proportion when resized. A labelled Expand session list action hides the detail pane entirely; Show session details restores the same pane, selection and active detail tab. Neither action changes archive contents. Tests cover pane sizing, explicit expansion/restoration and mapped Tk geometry under Classic and Prestige at representative content sizes. Verify on user's Windows display before claiming the visual issue resolved; exact DPI/appearance may differ.

## Monster History pane consistency

The Session History correction passed Windows CI run 2184. The Monster History page had the same unconstrained requested-size pattern, so it now shares the verified sash sizing policy. Its list and details panes have bounded requested heights, initially using a 55% list allocation. The view controls provide Split, Monster list and Details modes. Switching modes retains the original pane widgets, selection, filters, grouping, scope and current loot state; restoring Split returns the retained sash proportion, constrained to keep rows visible. Pending layout callbacks are cancelled on mode changes and destruction. Added a mapped-window regression across representative sizes and both appearance themes. Actual user display scaling and the latest CI remain unverified. No archive schema or target attribution changes.

## Exact segmentation frontier

Windows run 2188 passed the previous History and Monster History changes. Offline native review now optionally localizes missing independent spellings using a bounded exact segmentation graph. At each threshold, candidate edges consume indexed groups with the original occupied boundaries and permitted blank gaps; prefix/suffix reachability is reported as column positions, not candidate letters. Only a missing independent spelling triggers localization. Ambiguous labels are reachable but not verified, overlapping frontier extents do not identify an unknown letter, and an unresolved interval includes possible spacing. Width is limited to 128 columns. The full-ink reader, native cache and reward acceptance are unchanged; no extra live processing or corpus additions. Six tests cover missing interior, ambiguous labels, gap parity, small-mask full-search parity, optional threshold selection, and malformed geometry. Actual evidence and fresh CI are required before any production glyph changes.
