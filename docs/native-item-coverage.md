# Native item coverage and held-identity blocker report

The inventory distinguishes source observations, unique exact paired
shapes, single labels, joined labels and groups that actually pass the
complete exact decoder. It lists missing case-sensitive letters rather
than treating joined Ax as independent evidence of A and x.

The held-identity audit runs both recognition modes first. Only then
does the reviewed reference score the result and locate possible
training gaps. Missing label composition is distinguished from a
known spelling with unsupported pixels or competing paths. The
existing two-threshold gap locator is used for review-only proposals;
it never changes the index or supplies a recognition result.

Row, item identity and word denominators are separate. A clipped or
unaligned row counts its expected words as unavailable instead of
quietly reducing the denominator. Repeat captures of the same item
do not increase the identity count. An identity with any wrong read
is classified wrong; otherwise it is all-correct, mixed, or all-abstained.

This audit is deliberately offline and limited to the staged corpus.
It uses existing reviewed names, not a live item catalogue or OCR.
No new glyphs are trained and no tracker acceptance rules change.
