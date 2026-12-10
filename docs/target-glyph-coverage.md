# Target glyph coverage audit

Run against a retained evidence export without editing the game or application:

```
python target_evidence_audit.py diagnostics.zip --bundle --glyph-coverage
```

For standalone target evidence omit `--bundle`. The default geometry-only
report is unchanged. With the opt-in flag, eligible 8px and 10px crops are
checked with fixed reviewed observed-pair profiles. Reports identify failed
words and contiguous low-threshold foreground runs by tight name column
coordinates (exclusive stop). A joined run may include multiple letters.

Missing low/high/both shapes, contradictory labels, ambiguous labels and
unwitnessed pairs are separate review categories. A witnessed isolated run
does not establish a unique word: whole-word ambiguity remains a veto.
Counts include repeated occurrences and exact unique run shapes by height;
unique shapes are not independent gameplay samples. No candidate strings,
raw mask bytes, labels, or automatic training are added by this mode.
No live target, kill, or reward attribution behavior is changed.
