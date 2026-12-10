# 0.63.60: repeated consumable continuity (issue #83)

Initial audit was based on experimental 0.63.59. The following first two sections describe that initial shadow-only implementation; the release candidate changes are recorded below.

## Mechanism reproduced in a synthetic test

For a 32-row mask frame with two distinct anchors followed by 30 identical consumable-like rows, moving one row up yields a unique exact one-row overlap with one unique shared anchor. The production overlap function can return zero because stationary similarity is 30/32 = 0.9375, within its early zero-shift threshold. This is a reproducible possible undercount mechanism, not proof of the reported gameplay cause. A fully identical repeated frame has several exact hypotheses and no unique anchor; it cannot prove a new activation.

## Diagnostic addition

On the existing opt-in diagnostic path, examine repeated consumable-colour bottom rows in continuous confirmed chat. Skip clipping, resynchronisation, geometry changes and periodic alignment measurements. Examine changed frames; sample exact reused frames at most four times a second. Compare complete packed row masks within a 64-row/1M-pixel budget. Export only aggregate session counters in the Tahoma diagnostic report (also included when that report is bundled), not masks, text or inferred usage counts. Classifying the bottom rows as consumable colour does not identify a particular item or grade. Diagnostics are not enabled by default and no setting is added.

## Next gate

Run Windows CI and evaluate fresh gameplay evidence. Measure disagreement frequency and compare observed activations to independent ground truth. Recheck impact on capture timing, review queue and other reward types before any production overlap policy change. Do not infer missing usage from identical frames or from counts of shadow disagreements. Historical gate for the initial audit. The owner subsequently authorized experimental 0.63.60 publication.

## Capture-to-recognition funnel (second batch)

The opt-in `consumable_flow` report keeps a fixed histogram of accepted active capture intervals (50, 75, 100, 250, 500 ms boundaries and overflow), plus the maximum. It uses the same continuous-geometry cohort as the overlap shadow; no new capture polling or queue changes. The exclusive consumable-colour recognition cohort reports native/OCR/recovery/other accepted decisions, reviews, other output and no-mask/no-output exits. Shared palettes and unknown/unclassified rows remain outside the cohort. Counters are per session, including the batch evidence adapter; exports are detached. A long capture interval, an overlap disagreement or a review is not an independently verified missed activation. Recognition counters precede the worker veto and session accounting, so do not equate them to usage totals. Compare them alongside existing queue drops and resource diagnostics. No change to acceptance, OCR vote counts or released build.

## Experimental 0.63.60 release candidate

The production correction now selects a uniquely anchored exact majority overlap on stable continuous configured frames, only when the proposed displacement adds omitted exclusive consumable-colour rows. It neither infers uses from stationary frames nor bypasses recognition. Alternating enable/use patterns and consumables followed by damage are covered by tests. Short confirmed unclipped panels (3–8 rows) request 30 Hz when the OCR queue has at most one batch; other panels retain 20 Hz. Confirmed phase changes of one pixel may be suppressed only when both frames have blank boundary strips and the row count and pitch agree. Two verified D-Grade foreground mask pairs have exact replay fixtures. Diagnostic exports add actual queued/dropped job rows, capture decisions, and bounded anonymous pair-local transition scores. No ground-truth estimate of missing activations is fabricated. Live accuracy and resource effects remain experimental and must be checked with new gameplay evidence.
