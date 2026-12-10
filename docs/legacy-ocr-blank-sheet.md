# Legacy OCR blank-sheet avoidance

The legacy batch OCR sheet intentionally leaves yellow acquisitions blank
because they always go through isolated OCR. A batch containing only
yellow rows therefore previously launched Tesseract on an empty sheet.
Skip the shared process and its image allocation in this one case.
Every isolated read, independent alternative, numeric retry, event
ordering and duplicate event remains intact. Mixed batches preserve
the original fixed row layout and OCR hints.

This removes one unnecessary batch OCR invocation per all-yellow legacy
batch, not all OCR calls for the rows. No measured CPU saving is claimed.
Configured colour recognition and its vote rules are unchanged.
