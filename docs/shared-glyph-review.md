# Shared glyph review queues

The target audit and numeric evidence replay share exact-run failure
classification and review ranking. Target fingerprint IDs remain
unchanged; XP, SP and Adena each have a separate fingerprint namespace
and independently calibrated indexes.

```
python glyph_pair_replay.py evidence.zip labels.json --followup --glyph-coverage
```

The optional numeric_glyph_review report ranks unresolved field-local
runs by distinct failed field shapes, retained samples and occurrences.
The existing SHA-bound label document selects rows for replay; expected
amounts do not enter the coverage collector. The fixed followup decoder
is used regardless of the other comparison flags. If its result is
already available it is reused. Grammar-only failures and invalid
geometry are counted separately rather than used as glyph training.
Existing replay output is unchanged unless the optional flag is supplied.

This does not expand the corpus, authorize rewards, or alter live
recognition. The new queue exports no raw mask bytes or recognized
amounts; existing detailed numeric replay output retains its existing
research fields.
