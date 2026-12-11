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

## Follow-up: exact numeric 8 overlay

CI 48801564917 ran 2902 tests, two skipped, one failure and one error in newly authored semantic replay tests: row 1 of the historical 1609 fixture is a withheld Spiritshot review, not an accepted parseable message. Use independently documented fixture lines, and expect one correct plus one withheld baseline and replay. Keep baseline parsing inside existing replay error handling.

Reopened the exact completed ZIP and verified its SHA-256. Extracted all 16 numeric fields from the original 180/195 yellow masks (same five word spans, nine rows, no scaling). Only the isolated digit 8 in rows 01/04/07 is used as training; 01 and 04 share a mask pair, 07 has a distinct low mask, all share the high mask. Two distinct observed pairs, not necessarily new to every prior library. Row 10 (184) and the 12 previously accepted Adena samples are reserved controls. Store packed masks and per-field SHA-256 only. Offline overlay on existing exact paired numeric index, retain competing labels and historical training controls; no live integration or whole-field template acceptance. Four new/updated replay and numeric checks await CI. No claim of recovery until actual decoder output is available. No publication.

## Follow-up: verified first numeric result and broader field controls

CI 48805591467 passed 2904 tests (2 skipped). Exact digit-8 overlay recovered 182 and 208 in training fields; 138 and reserved 184 remain unavailable. Baseline 8/16 and overlay 10/16 numeric candidates correct; no wrong values or losses of previously correct field candidates. None of these constitutes a full live reward acceptance. Reopened exact source archive and confirmed checksum, original 180/195 masks and isolated boundaries for all digits of rows 01/04/07. Add a separate all-digit overlay using nine isolated observations only from those same three fields (including digit 3 low f042618423f0 / high 7042608423f0); preserve conflicts and all thirteen reserved fields, compare historical 11:49 training AND control fields, validate malformed inputs. Do not change the original digit-eight experiment. Separately retain paired 180/195 foreground masks from reserved Bone Arrow rows 02/09/11, 33/34/22 respectively. Mask-carrier RGB is not original OCR input; compare strict layout, six original paired tokens, three numeric modes and composed name words independently of complete stack candidate. No name or quantity from these three rows enters training, and no live changes or additional acceptance rules. Four additional regression methods await CI; actual new decoder results unknown. No publication.
