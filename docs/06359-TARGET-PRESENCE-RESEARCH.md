# 0.63.59 — Offline target presence and attribution research

Starting point: published 0.63.58 experimental commit 30400a29d3f1278d590343efe464efdbe0e23ae5. Publishing run 48484664022 passed Windows tests, portable build, experimental publication and the existing three-release retention step. Do not change the experimental branch during testing.

## Two-icon positive presence witness

All reviewed captures use a 160x45 frame and name rectangle (19,4,125,18). The left gold icon and right close icon are distinct from the name and red fill. Inspect rectangles (2,7,15,13) and (144,7,11,13) using channel bounds r>=t, g>=t-25, b>=t-70, t=150 and 190. Required bits are the intersection of the 20 visible 0.63.56 training frames 262..281; allowed bits are their union. Require all four masks to contain every required bit and no bits outside their allowed envelopes. No translation, scaling, fuzzy repair, learned name, health or death inference. A mismatch is unknown, not absence. The threshold choice and rectangles were researched offline; these are fixed retrospectively evaluated cohorts, not a blind prospective trial.

Actual SHA-bound replays of the three retained bundles:

| Cohort | Visible witness | Visible abstention | Absent abstention | False witness |
|---|---:|---:|---:|---:|
| 0.63.56 training/control (262..293) | 20 | 0 | 12 | 0 |
| 0.63.57 03:05 (550..584 retained) | 8 | 1 | 23 | 0 |
| 0.63.57 04:21 (2208..2262 retained) | 15 | 0 | 17 | 0 |

Later cohorts: 23/24 visible witnesses, all 40 absent captures abstain. Frame 552 has three extra high-threshold left-icon bits; it remains a control, not a new training example. Counts are correlated retained captures, not independent gameplay sessions or accuracy rates. Both filled and empty-red visible frames are covered. No target absence, kill or target-loot authority.

## Offline replay and composition

The witness can be composed with the existing TargetRecognition presence interface. Run:

`python target_icon_replay.py <0.63.56-bundle.zip> docs/evidence/06356-target-icon-labels.json --training`

This verifies the exact original archive digest, positive IDs and reproduced packed envelope. For later bundles use their existing SHA-bound target label documents without --training. Optional --native-names compares the existing staged followup native name candidate with and without the icon gate. The gate can only withhold a candidate, not manufacture or repair one. Name gating was tested with injected candidates; the combined full current native pipeline was not locally executed because the source ZIP predates those changes. No live scheduler, persistence, reward recognition or kill tracking changes.

54 focused local tests passed, including eight new tests for envelope reconstruction, invalid geometry, changed pixels, bright/blank frames, both-icon requirement, presence/name composition, real synthetic ZIP replay, digest mismatch, unknown sample handling and gated name scoring. Original evidence replay used the older local source checkout plus the new code; the committed new modules/tests/label file match the tested blobs. Full Windows CI must confirm the current branch. No version bump or release publication.
