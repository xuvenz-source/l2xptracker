# Reviewed 0.63.64 diagnostic cohort

Archive: l2-diagnostic-bundle-20261211T112840248349Z-decde140c904.zip
SHA-256: 68932a38f797a8edc025867eb46c2f10191833c4d1e4ae868bbf34fa44e7850f

All 27 retained raw row images were inspected at 3x nearest-neighbour display. Semantic labels use the visible message, not the OCR text or template description. The 11 uncertain rows contain 4 currency messages (182, 138, 208, 184), 3 Bone Arrow stacks (33, 34, 22), Charcoal, Animal Bone, Scroll: Enchant Armor (D-Grade), and a D-Grade Soulshot activation. The other 16 samples comprise 12 currency, 2 XP/SP and 2 activation messages. The visible currency prefix is "obtained" even for several retained canonical "earned" native outputs; both have identical event semantics. Soulshot labels count one activation, not weapon-dependent unit consumption. No image bytes committed. All examples are selected retained diagnostic rows, not a representative random sample or capture completeness test. The active 11:27:13 export overlaps this cohort and is not an independent holdout.

Important disagreements: row-07 visibly 208, recorded uncertain headline 205; rows 01/04/10 contain 8 rather than 6; row-09 visibly 34 not 24; row-08 D-Grade, not OCR B/C/O. Prior uncertain outcomes are withheld, not erroneous credited rewards. Do not train on the OCR guesses. No template or live acceptance policy modified in this batch.

Replay command (run with application dependencies available):

```sh
python replay_diagnostic_zip.py /path/to/l2-diagnostic-bundle-20261211T112840248349Z-decde140c904.zip --tahoma on --labels evidence_labels/06364-20261211T112840.json --require-reviewed-safety
```

The replay now reports the recorded semantic baseline and transition counts against these same labels. An incomplete replay remains unavailable; a newly accepted review must be correct, not merely accepted. Actual replay on this external archive has not been executed in the connector environment. Two new regression tests exercise baseline preservation on replay failure and summary parity. CI 48795291771 passed for the preceding context audit. Do not treat review abstentions or selected-sample counts as capture accuracy. No release.
