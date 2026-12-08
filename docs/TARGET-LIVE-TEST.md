# 0.63.53 target evidence: first live test

This is an evidence-only experimental candidate. No live target-name
OCR, verified enemy deaths, or per-enemy reward attribution is enabled.
Existing chat, XP/SP, adena, loot, HP/MP and progression must remain
authoritative and unchanged by target evidence.

## Before collecting

- Use the experimental build when it is published; check the displayed version.
- In Settings > Tracking > Calibrate target frame, focus the game and
  select an enemy with a readable name. Draw the entire compact target
  panel, then its tight name-only rectangle with blank margins on all
  sides. Do not include other text or the HP bar in the name rectangle.
- Save both selections. Keep the client size and target panel position
  unchanged. Export a manual target evidence ZIP from the editor if
  calibration needs immediate review.
- In Settings > Advanced, enable Collect target-frame evidence before
  starting the session. Enable chat OCR evidence and resource recording
  if gathering the existing tracker diagnostics as well. The target
  checkbox is deliberately off after a restart.

## First short session: geometry and presence

Use a few different ordinary enemy names, including multiword and short
names, and names with descenders or punctuation if naturally available.
Hold each selection for several seconds, then deselect and remain in
the same view for several seconds. Repeat against different normal
backgrounds and with full/partially depleted target health. Do not
assume an empty crop means a verified absence.

Stop the session and wait for its buffered chat processing to finish.
Save the full diagnostic bundle in Advanced. Verify that the target
component is included and review crops before sharing. If it is absent,
send the aggregate diagnostic report anyway: sampler counters can
distinguish no attempts from capture/record rejection. Export before
starting another session, resetting or closing, because retained target
evidence is not automatically saved.

## Second independent session: holdout and regression

Repeat with different targets or a different farming session, keeping
the same calibration/client geometry. Keep this bundle separate from
the first. The first session can be used for native group/presence
training; the second is independent evaluation. Do not use one bundle
for both or train on its held-out labels. Check ordinary XP, adena, loot,
vitals and HUD responsiveness while target evidence is enabled.

## Optional short capture safety check

Pause while tracking; target sampling should stop while vitals continue
as usual. Resume, tab away and back, and test a deliberately obscured
target panel if practical. Do not move the target panel mid-collection.
Rebinding any area retires collection until a new session. A guard
rejection may be conservative; do not weaken capture checks to obtain
more images. If testing rebinding, export evidence first.

## Developer review order

1. Inspect full bundle manifest, sampler counts, and resource timings.
2. Run target_evidence_audit.py on both target components. Check geometry
   and thresholds before choosing training boundaries or anchor areas.
3. Generate review packets with target_labels.py; label independently.
4. Train on the first session and evaluate on the second using
   target_glyph_replay.py and target_pipeline_replay.py. Compare provisional
   OCR independently if useful.
5. Inspect actual false presence, false names, false absence, ambiguity
   and abstention; do not equate synthetic test success with game accuracy.
6. Keep live reward attribution disabled until prospective temporal
   evidence supports the scheduler, presence/identity continuity and
   correct attribution. Sparse two-second crops cannot prove kills.

No gameplay samples or measured accuracy are available at this stage.

Starting with the next candidate, the aggregate report records a target
evidence setup state even when no sampler exists. This distinguishes an
opt-out, missing/invalid/disabled calibration, mismatched binding, setup
failure and a configured sampler with no accepted crops. The report
contains no target/window identity or additional images. Setup state is
latched at session start (except an exceptional poll disable).
