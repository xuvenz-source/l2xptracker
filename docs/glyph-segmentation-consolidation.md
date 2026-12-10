# Exact glyph segmentation consolidation

The paired observed search now prepares column occupancy, eligible group
ends, next-ink boundaries, sorted widths and immutable threshold indexes
once per word. Witnessed and independent searches share that context
and the existing call-local segment lookup cache, but retain separate
path memoization and independent ambiguity decisions. The broad veto
still runs whenever a witnessed path succeeds.

The same group-end boundary primitive is used by distinct-spelling and
paired-path searches. Their ambiguity policies remain different:
identical spelling across multiple paths is allowed only by the
distinct-spelling policy. Joined glyphs may still contain interior blank
columns, and weak strong-mask edges remain restricted to the existing
8px target research profile.

The observed index loader also explicitly rejects decoded packed hex
with missing bytes, including whitespace-only inputs. No glyph records,
thresholds, acceptance policy or live attribution authority are changed.

Regression tests count geometry and lookup calls and preserve the
independent ambiguity veto. Existing capture parity and joined-glyph
tests remain the behavioral oracle. Reduced setup calls are a structural
improvement, not a measured live CPU saving.
