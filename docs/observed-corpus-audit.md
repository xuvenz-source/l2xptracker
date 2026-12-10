# Observed corpus self-check

```
python observed_corpus_audit.py
```

Reports each stored pair against its own complete exact segmentation and
independent veto indexes. Covers baseline/temporal chat, both target
geometry profiles, narrow target expansion/review modes, and all staged
numeric modes. It separates joined groups, punctuation and single
characters, and distinguishes missing expected numeric labels from known
labels with no uniquely verified path. A fingerprint includes every
stored pair, label and decoder outcome in deterministic order.

This is an in-sample corpus consistency audit, not held-out accuracy.
No synthetic masks are promoted to the glyph library and no acceptance
rules are changed. A label can have some verified and some blocked
variants. Numeric entries are scored at the glyph-path stage, before
complete field grammar; an isolated comma is not a valid numeric field.
