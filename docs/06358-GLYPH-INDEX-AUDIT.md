# Historical glyph index consolidation and audit — 0.63.58

The 134-commit head (24d67f1d03192c0bf079b54ab0ec53ac1ebeb058) passed Windows CI run 48482557689.

## Historical index memory work (previous batch)

Compiled pooled, paired and legacy item/descender indexes are read-only, with equal label sets interned within each index. Detached mutable copies are explicitly used by offline overlays. On the supplied 59-commit source snapshot plus the index changes, a deliberately fully populated benchmark held 34 indexes and 7,088 shape entries before and after. Distinct label-set objects fell from 7,088 to 1,830. Retained tracemalloc allocations fell from 2,147,182 to 1,026,654 bytes (52.2%). The isolated cold build was slightly slower under tracing (132 to 149 ms, single runs). These are not application RAM or CPU measurements.

## Packed geometry and compatibility audit (current batch)

The static compatible-geometry audit now uses cached integer outer-column masks for correctly sized packed glyphs. The existing NumPy behavior is retained for unusual-length packed inputs. The exact original integer (including unused bits) is preserved for the nesting check; no normalization, acceptance policy, label selection, or live recognition changes.

On the older local checkout with the relevant patches, all static geometry report values matched the NumPy reference. Ten batches of 30 warm report calls: median 4.593 ms using reference edge checks, 0.796 ms using packed edge checks (82.7% less elapsed time for this isolated operation). Static corpus geometry is already cached in normal diagnostic reporting, so this is not a measured export latency or live CPU improvement.

Offline joined-glyph overlays now make one detached copy per changed profile/threshold/height. The cross-bundle lookup does not evaluate the baseline lookup when an overlay already exists. All existing eligibility and conflict checks are unchanged.

Run `python glyph_index_audit.py` to emit order-independent SHA-256 fingerprints for all compiled historical indexes, with separate height, profile, threshold and exclusion identifiers. Compare reports between source revisions to identify semantic shape/label changes. Fingerprints include exact packed bytes and sorted label tuples; ambiguous labels are preserved. This is an inventory audit, not a live recognition benchmark or coverage of every newer research corpus.

A fresh extraction of the original supplied source ZIP generated a byte-identical audit report to the locally patched checkout (34 indexes, 7,088 shape entries). Five new regression tests include 3,072 packed-edge comparisons, report parity, fingerprint order/type independence and overlay copy counts. 55 selected local tests passed. Local testing used the older source snapshot plus these relevant changes and the temporary mss capture tripwire. The full current branch still requires Windows CI. No new live authority or release.
