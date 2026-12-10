# Bounded observed-word caching

The static observed chat, target and numeric readers reuse a bounded
512-entry exact-mask cache. The cache key includes both foreground masks,
dimensions, profile, gap policy, thresholds, weak-edge policy and the
identity of all three detached immutable indexes. The index references
remain alive while cached, so a rebuilt index cannot alias an older
index through reuse of an object ID. Mutable overlays bypass the cache.
Successes and abstentions are cached; exceptions and mutable result
dictionaries are not. Every miss still runs both exact path searches
when required. No change to presence, reward, numeric grammar or fill
gates; only research decoder results are reused.

A regression enumerates reviewed joined and punctuation records and
compares cached and uncached results, including abstentions. Target
geometry now rejects malformed/blank masks before unpacking bounds.
Call counts/cache hits are structural tests, not live CPU or accuracy
measurements.
