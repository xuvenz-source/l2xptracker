# Cross-recording glyph review

```
python consolidate_glyph_evidence.py --target-bundle first.zip --target-bundle second.zip --vital second.zip --chat rows.zip labels.json
```

Up to 32 explicitly selected archives/components are processed locally.
The existing bounded readers validate input; chat rows still require a
digest-bound independent label document. Archive content digests identify
sources and byte-identical duplicate selections are skipped. Conflicting
duplicate selections are rejected. No filenames or raw glyph bytes enter
the consolidated output.

The complete in-memory queues are merged before selecting the top 50 per
profile. Exact word/field fingerprints are unioned, not summed. Ranking
uses distinct affected word shapes, distinct source archives, retained
samples, occurrences and stable ID. A glyph below every per-export
cutoff can still become a top candidate across exports. First-example
coordinates retain source provenance. Overlapping snapshots are not
independent recordings; counts of retained observations may overlap.
No automatic training, live recognition or reward decisions are made.
