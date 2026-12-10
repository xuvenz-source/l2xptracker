# 0.63.59 experimental candidate preparation

Candidate branch: dev/06359-target-attribution, PR #82.

## Included development

- Exact reviewed reward witnesses and spelling quarantine for observed errors.
- Source-labelled item and target glyph expansions, independent staged Adena,
  SP and grade comparisons, and source-bound archive replay.
- Evidence-only native personal singular and green stack comparison, including
  independent quantity diagnostics and separately timed operations.
- Atomic aggregate comparison summaries under the existing diagnostic setting.
- Target attribution groundwork and target evidence retained independently
  of kill claims.

## Validation

The last pre-candidate unit-test run (69b17c7) completed 2487 tests, zero
failures, two skips. Retained training/control replays do not measure
independent live accuracy. The new green historical corpus expanded exact
pairs from 29 to 36 at 9px and 31 to 38 at 12px; reserved Coal recovered.
The three historical full acquisition comparisons still abstain.

This branch now requests the existing Windows portable build, release
version availability check, and verified same-channel delta reconstruction.
The frozen executable must also initialize the staged name, number, target
and diagnostic libraries and pass known positive and blank probes.
These probes test packaging only, not gameplay. The normal release workflow
still publishes only on an approved experimental branch push/dispatch.
No release or merge is authorized by candidate preparation.

Before publishing: require successful test/build jobs on the exact
candidate commit, confirm no existing tag or draft, and verify the
portable artifact/checksum and compatible updater base. Fresh gameplay
and clean-PC installation testing remain outside CI.
