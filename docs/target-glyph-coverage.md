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

## Prioritized review queue

The optional coverage report now contains a `review_queue`, limited to the
top 50 unresolved exact run shapes, with an explicit omitted count.
The stable SHA-256 ID distinguishes height, width and both threshold
masks. Rank is by distinct affected failed-word shapes, then retained
sample count, then occurrences, then ID for deterministic ties. A shape
seen twice in one sample counts once toward sample coverage. The first
sample ID and tight name coordinates provide a reproducible review
location. Sample ordinal is one-based among eligible audited crops.
Witnessed runs are excluded, even when a word has competing segmentation
paths; those remain visible in the word-level failure counts.

Queue ranking is a review heuristic, not a predicted accuracy gain.
No proposed character labels or glyph bytes are exported and no training
or live recognition is performed by the queue.
