# Historical native item composition

Reuse the repository's SHA-256-validated historical training records
and separately reviewed targeted observations, restricted to name
groups of one or two ASCII letters, apostrophe and period. Each pair
must pass the existing exact shape builder; unsupported labels and
geometry are counted as rejections. No digit or colour-profile pooling.

The expanded corpus is separate from the strict identity-held-out
experiment because older source-row identifiers do not carry full
item names. The historical word replay excludes matching source IDs
and reports baseline, expanded, and expanded-with-legacy-veto outcomes.
A different capture can still contain the same name or foreground;
this is not proof of novel-item generalisation. Inventory distinguishes
new unique pairs and labels from total observations. Legacy conflicts
remain visible. No live recognition changes or automatic training.
