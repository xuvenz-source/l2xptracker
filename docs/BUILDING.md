# Windows development and portable builds

## Run from source

Use 64-bit Python 3.12, Tcl/Tk and a trusted Windows Tesseract installation containing English language data (`tessdata/eng.traineddata`).

From the repository root, run `Start Tracker.bat`, or install `requirements.txt` in a virtual environment and run `python tracker.py`.

## Regression tests

```sh
python -m unittest discover -s tests -v
```

Run from the repository root so application modules and sibling test fixtures resolve. Windows is required for full native HUD/capture and desktop tests; environments without a display may skip GUI tests. Version-named regression files intentionally preserve historical edge cases.

## Build a distributable

1. On Windows x64, double-click `Build Portable.bat`. Internet access is required for build dependencies.
2. For a custom OCR installation, pass the Tesseract directory as its first argument. Alternatively run `python build_portable.py --tesseract "C:\\Program Files\\Tesseract-OCR"` after installing `requirements-build.txt`.
3. The script builds and smoke-tests the frozen app and updater, packages only the embedded updater under `_internal/updater`, copies dependency notices, and validates the resulting versioned ZIP in `Share with friends/`.
4. Test the full ZIP on another Windows x64 computer before sharing. Do not share only the executable.

Version and archive names come from `version.py`. Never commit build outputs, ZIPs, private session data or local virtual environments. See [release process](RELEASING.md) and [third-party notices](../THIRD%20PARTY.txt). Builds are unsigned; automated tests do not replace live testing.

## Replay retained diagnostic evidence offline

Run from the source checkout with the normal Python dependencies:

```sh
python replay_diagnostic_zip.py "path/to/l2-evidence-snapshot.zip" --tahoma on
python replay_diagnostic_zip.py "path/to/l2-diagnostic-bundle.zip" --tahoma on --strict
```

The same tool accepts standalone OCR evidence ZIPs. Choose the Tahoma
comparison setting explicitly; historical manifests do not reliably record
it. The recorded palette and numeric-template preference are used. The
tool does not invoke Tesseract, capture the game, update a session, extract
archive files or send data anywhere. Its report omits recorded chat text,
player names and pixels.

Each ordered OCR vote is supplied only if its recorded padded PNG matches
the currently requested OCR input exactly, including resampling mode. The
fixed isolated numeric retry path is also supported. Newly recorded passes
include the preparation profile (line PSM 7 or isolated digits PSM 8,
including fixed margins and scaling). A declared profile must match before
reusing a vote. Older exports rely on the current fixed call path and
recorded order; matched legacy votes are counted separately.
Changed input, missing votes and incomplete wrapped-row evidence are
reported as incomplete replay, not simulated successful reads. Fewer OCR
requests may legitimately leave unused recorded votes. A strict run fails
on incomplete replay, unexpected outcome counts or changed/withheld
previously accepted events or already credited partial XP/SP fields.
Previously reviewed/partial rows that now
produce a parsed event are labelled candidate recoveries and require visual
inspection before treating them as correct.

A successful replay compares previous observations under the selected
configuration; it is not independent accuracy validation. Use the existing
production release gates and visually verified fixtures alongside this tool.
Keep diagnostic ZIPs local and do not commit private captures to Git.

## Historical fill comparison

```sh
python fill_endpoint_replay.py
```

This developer-only audit compares the existing fill estimator, active-band
comparison and paired-endpoint comparison on the 1328, 1441 and 1457
historical vital cohorts. It reports all retained observations and a second
denominator deduplicated by resource type, exact paired masks, dimensions
and numeric claim. It separates unavailable numeric readings, abstentions
and incompatible estimates. Different claims for the same mask are flagged,
not assumed to be errors. The candidate never receives the numeric ratio
when choosing an endpoint. The resulting compatibility is not independent
ground truth or permission to change live verification.

## Replay vital diagnostic archives

```sh
python replay_vital_evidence.py "path/to/l2-diagnostic-bundle.zip"
python replay_vital_evidence.py "path/to/l2-evidence-snapshot.zip"
```

The bounded audit accepts full vital histories or recent observations,
without double counting the full report's latest-sample aliases. It checks
packed-mask dimensions, padding, declared colour thresholds, nesting and
occupancy counts, then reproduces the frozen production and paired endpoint
estimates. It re-runs both exact native threshold decoders, reports any
change from the recorded numeric claims separately, and counts exact paired-mask/claim duplicates. The recorded claims are not independent labels.
Darker research masks are validated and separately evaluated by the unchanged
production geometry, with compatibility and near-full false-positive counts
by resource, profile and cohort. These are observation counts, not deduplicated
paired-mask claims, and never enter live candidate fill measurements. Missing evidence is distinct from malformed observations.
The output omits raw masks, numeric pairs and chat text; empty or invalid
observations or changed native digit claims produce a nonzero exit status. This is a developer comparison
tool, not a live recognition path or automatic truth validator.
