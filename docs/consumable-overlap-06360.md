# 0.63.60: repeated consumable continuity (issue #83)

This branch is based on published experimental 0.63.59. It does not change the version, accepted events, scroll decisions or costs.

## Mechanism reproduced in a synthetic test

For a 32-row mask frame with two distinct anchors followed by 30 identical consumable-like rows, moving one row up yields a unique exact one-row overlap with one unique shared anchor. The production overlap function can return zero because stationary similarity is 30/32 = 0.9375, within its early zero-shift threshold. This is a reproducible possible undercount mechanism, not proof of the reported gameplay cause. A fully identical repeated frame has several exact hypotheses and no unique anchor; it cannot prove a new activation.

## Diagnostic addition

On the existing opt-in diagnostic path, examine repeated consumable-colour bottom rows in continuous confirmed chat. Skip clipping, resynchronisation, geometry changes and periodic alignment measurements. Examine changed frames; sample exact reused frames at most four times a second. Compare complete packed row masks within a 64-row/1M-pixel budget. Export only aggregate session counters in the Tahoma diagnostic report (also included when that report is bundled), not masks, text or inferred usage counts. Classifying the bottom rows as consumable colour does not identify a particular item or grade. Diagnostics are not enabled by default and no setting is added.

## Next gate

Run Windows CI and evaluate fresh gameplay evidence. Measure disagreement frequency and compare observed activations to independent ground truth. Recheck impact on capture timing, review queue and other reward types before any production overlap policy change. Do not infer missing usage from identical frames or from counts of shadow disagreements. No release authorized by this draft.

## Capture-to-recognition funnel (second batch)

The opt-in `consumable_flow` report keeps a fixed histogram of accepted active capture intervals (50, 75, 100, 250, 500 ms boundaries and overflow), plus the maximum. It uses the same continuous-geometry cohort as the overlap shadow; no new capture polling or queue changes. The exclusive consumable-colour recognition cohort reports native/OCR/recovery/other accepted decisions, reviews, other output and no-mask/no-output exits. Shared palettes and unknown/unclassified rows remain outside the cohort. Counters are per session, including the batch evidence adapter; exports are detached. A long capture interval, an overlap disagreement or a review is not an independently verified missed activation. Recognition counters precede the worker veto and session accounting, so do not equate them to usage totals. Compare them alongside existing queue drops and resource diagnostics. No change to acceptance, OCR vote counts or released build.
