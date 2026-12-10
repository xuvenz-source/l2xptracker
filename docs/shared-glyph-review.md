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

## Chat text profiles

The same opt-in flag also includes `chat_glyph_review`, with isolated
green item, yellow acquisition and blue consumable review queues.
Yellow and blue use their existing temporal observed-pair readers;
green uses its existing independent exact threshold reader and does not
claim same-capture pair provenance. Known agreeing green runs do not
enter the missing-pair queue. Green rows can now be selected in the
SHA-bound label document with profile `item` and are scored only in an
`independent` mode. Existing yellow/blue modes are unchanged; only the
temporal result is collected to avoid counting each crop twice.
The collector uses the same row layout and token results as the reader.
It does not authorize names, quantities, consumable deductions or loot.

## Compact HP/MP status digits

```
python replay_vital_evidence.py diagnostics.zip --glyph-coverage
```

The optional vital_glyph_review section handles existing full and recent
vital evidence formats. HP and MP use separate fingerprints and queues
despite their shared 140/175 luminance font. The reviewed degraded HP
witness is counted separately and never transferred to MP. Known agreeing
digits are not missing-pair defects. Cropped borders, unsupported geometry,
threshold conflicts, vanished upper-threshold ink and broken column
geometry are distinguished. The numeric field comparison does not use
recorded decoded claims or fill fractions as ground truth. Existing
endpoint/fill replay is unchanged, including its invalid-observation
handling; only valid observations enter the optional collector.
