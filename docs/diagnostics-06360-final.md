# 0.63.60 final evidence review

Sources: diagnostic bundles 20261210T165149753863Z-ebcb67b80bd4 and 20261210T170842153697Z-f51f2e698b8f. Both report experimental 0.63.60. Do not treat process-lifetime counters as independent session counters. Flow counters are collection-specific; the capture lifetime totals 14,480 then 35,151 support the two distinct flow cohorts (14,480 and 20,671).

| Metric | Earlier | Later |
|---|---:|---:|
| Active frames | 14,480 | 20,671 |
| Submitted rows | 138 | 84 |
| Exclusive consumable hue rows | 32 | 2 |
| Accepted native / OCR | 31 / 0 | 1 / 1 |
| Review | 1 | 0 |
| Queue drops | 0 | 0 |
| No-overlap frames | 312 | 0 |
| Anchored corrections | 0 | 0 |
| Interval samples | 13,746 | 20,240 |
| Intervals <=50 ms | 12,665 | 18,703 |
| Longest cohort interval | 94 ms | 93 ms |

33/34 observed consumable recognition decisions accepted; not recall, correctness, or physical consumption. Later collection includes a Spiritshot native witness in lifetime counts and a different final queued view; no controlled ground truth, so no regression magnitude or actual missing activation count can be inferred. Earlier raw row-01 visibly D-Grade despite OCR C/O/0; authorize only its exact 9x129 dual-mask witness. No inferred grades.

Both latest queued crops are 345x113 with configured pitch 16, commonly adopted 18, phase 13/14. Visible scrollbar/buttons inside the left 20 pixels and translucent background are concrete contamination risks. At tolerance 25, each retained crop has 68 palette-matched pixels in those first 20 columns, matching other-colour; no XP/Adena/item/consumable hue there. This is a single-crop observation, not proof of transition cause. Exact tail audit sampled 11,048 / 18,155 frames but found zero exact repeated consumable tails and zero corrections. Trace retained zero-shift samples have best shift zero; do not turn these into synthetic uses. Earlier positive shifts show several alternating hue sequences, with low/moderate Dice and no verified exact anchored correction. No safe broad overlap relaxation supported by these traces.

Controlled next test: expand to 10–12 visible lines, rebind text-only rectangle starting just before first glyph (exclude scrollbar and borders, include full bottom line and enough width), verify pitch 18 or auto-fit, use unchanged weapon/grade. Starting minus ending stack plus acquisitions minus non-use removals = physical units consumed; divide by verified two units per activation only for fixed-weapon setup. Compare actual activations to tracker activations, not expenditure alone. If in-game UI does not emit a use message for every activation, screen-only chat cannot establish missing uses. Do not assume one use line per attack without verification.

Resource lifetime: CPU 10.46% then 11.63% of one logical core (excludes OCR child); peaks 159.5 and 163.5 MiB; queue peak one, no overflow. Target evidence 280 then 403 accepted captures (collection-specific), 32 retained per bundle; no synchronization/kill attribution implied. Later vital first-display native or native-endpoint: HP 4398/4444; MP 4418/4444. These are monitor outputs, not independently verified numerical accuracy.

Changes: exact D-grade witness and foreground-only replay; capture guidance in settings. No change to scroll threshold, capture cadence, inferred activation policy or existing cost schema. Windows tests and live verification required before release. No publication.

## Follow-up shadow comparison

Transition trace schema 2 adds left-edge probe scores, exact hypotheses and per-row removed pixel counts for retained samples only (at least 100px wide). It evaluates the same mask pairs minus the leftmost 20 columns, without modifying live masks, shift, queue or accounting. The fixed strip is a comparison derived from this specific capture layout, not a general scrollbar detector. Synthetic regression exercises stationary UI pixels and an exact shared anchor. Compare original vs trimmed candidate scores in future evidence, but do not automatically accept a trimmed shift. Directly re-extracted the D-grade replay from row-01/raw.png in the original earlier bundle: both 9×129 foreground mask SHA-256 values match the committed witness. Package CI is enabled for this same-repository PR only; publishing conditions and version unchanged. The candidate package is for smoke validation, not distribution or delta generation until version authorization.

## Consolidation follow-up

Windows run 48602310759 executed 2,578 tests; one failed on high-threshold replay fixture bytes, two skipped. The original row-01/raw.png was re-extracted and the test bytes corrected to the existing verified checksum (4e5b35ef40c7fa981d0868b5fbee072edac4d32709bf7a77a0ce0fc72d215c40); production authorization unchanged. Flow schema 3 additionally records nonexclusive continuity exclusions (baseline, unconfirmed geometry, bottom clipping, return from obscuration, prior overlap failure, rectangle change, alignment sample, mask context change) and actual resynchronisation resets. No changed thresholds, cadence, recognition or accounting in this follow-up. Full CI and portable smoke build still required.

## Eligibility sampling refinement (0.63.61 development)

The earlier trace rate limit consumed its two-second slot even when the frame pair had no exclusive consumable hue or no incoming use. Schema 3 separates eligibility probes (at most every 0.5 seconds per reason while a sample slot is available) from retained samples (at most every two seconds per reason; unchanged 12-sample cap). Reports add fixed counters for attempted, unchanged-mask, no-exclusive-consumable, no-incoming-consumable and retained probes. Exceptions remain counted separately. The short-panel geometry, privacy properties, live overlap decisions, OCR and accounting remain unchanged. Eligibility work may increase in opt-in diagnostics; compare CPU and captured trace quality on real evidence. Probe counts are neither activation counts nor a complete frame census.
