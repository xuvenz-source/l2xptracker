# Reproducible foreground fixture extraction

```
python extract_reviewed_foregrounds.py evidence.zip --sha256 <archive-digest> --row row-02 adena --row row-07 adena
```

Select reviewed rows explicitly. The output is JSON containing compressed
packed foregrounds, exact threshold digests, original geometry and
archive identity. There are no OCR claims or raw RGB images. This avoids
manual reconstruction of low/high encoded strings and makes it possible
to compare exact source hashes before adding regression fixtures.
Existing chat geometry and colour rules apply. Bottom-edge evidence is
flagged, not promoted to live recognition. Duplicate ZIP member names,
unaligned thresholds, invalid profile, clipped top/side foreground and
oversized input fail closed. No training or recognition changes.

The 10:53 reserved row 08 had an accidental transposition in the
encoded threshold strings: low uses BzklJNh+ASjUAV, high uses
BzklJNh8ASjUAV. Corrected against the original diagnostic archive,
with its original two expected SHA-256 values retained.
