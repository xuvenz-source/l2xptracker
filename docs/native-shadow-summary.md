# Structured native shadow diagnostics

The existing Tahoma report now includes native_composition_summary,
computed from the exact same detached process counter snapshot as counts.
Green singular, yellow singular and green stack remain separate.
Stack full-message and quantity metrics have separate candidate counts,
joint transitions and accepted-control/withheld abstention denominators.
No rates are inferred from accepted events as if they were ground truth.

Each successful comparison increments a fixed cohort marker and its
outcome/reason/transition counters together under one lock. Existing
single-counter milestone behaviour remains unchanged. Batch milestone
logging happens after releasing the lock. Summaries detect incomplete
or inconsistent snapshots and decline to derive cohort abstentions.
Old exports without cohort markers remain readable but incomplete when
they contain shadow observations. Errors are counted separately, not
included in completed comparisons. No additional recognition work,
image or candidate data or accounting changes.
