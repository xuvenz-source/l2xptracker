# Offline resource report comparison

Run `python compare_resource_reports.py baseline.json candidate.json`
with standalone resource diagnostic reports. The output compares only
retained samples, separating interval state, capture state, HUD enabled
and globe configuration. CPU means are weighted by interval length;
mixed/invalid intervals are excluded and counted. Unmatched groups have
no delta. Spike share is compared only under the same threshold and
nominal cadence. Missing activity counters are reported separately from
zero completed calls.

Use this alongside lifetime summaries and the full recognition report.
The retained window may represent only the end of a long session. State
matching cannot ensure equal scene complexity, workload, hardware or
capture rates. Process CPU excludes OCR children. No timing improvement
or leak conclusion is implied by the comparison alone.

Idle and draining groups accept the recorder's actual null capture state;
tracking/paused intervals with unknown capture are still excluded. Each
group includes known/missing sample denominators for delay, queue and RAM
observations, plus median and peak working set. A logical CPU count match
is reported, but does not establish hardware or workload equivalence.

New reports also record whether capture state, tracking state, HUD and
globe configuration match at both interval endpoints. Known changes are
excluded from the comparison; older reports remain comparable only as
endpoint-unknown observations, with explicit denominators. No extra
native measurements or change to sample cadence. Matching endpoints do
not prove unchanged intermediate state or equivalent workload.

Either input may now be a full diagnostic ZIP instead of a standalone
JSON. The comparator reads only the exact root resource member, validates
archive/member bounds and duplicate names, and does not extract any files.

The already-instrumented target evidence poll is registered in the
bounded performance timer registry. Previously the timer name was missing,
so its measurements were silently discarded. Future aggregate and spike
reports can expose due-poll cost, including guarded capture and evidence
retention, without adding a new timer invocation or sampling frequency.

New recent-evidence snapshots include the recorder's sampling cadence and
spike threshold so their embedded resource reports can be compared using
the same tool. Selected timeline and event records are detached together
with one memo to avoid duplicate copies of shared nested arrays. Reports
remain independent of later recorder mutations. Old snapshots that lack
sampling policy are not treated as having a known threshold.

Older recent snapshots without an explicit threshold still support
weighted CPU comparisons; the spike-rate delta is withheld even when
both reports lack a threshold. Malformed explicitly declared thresholds
remain invalid. This preserves useful historical evidence without
assuming the policy used by an earlier build.

Optional diagnostic stages log process-wide GDI and USER endpoints alongside
working-set endpoints in the existing local diagnostic log. These queries
run only around explicit diagnostic actions, not on capture ticks. Failed
queries are unknown, not zero, and cannot block export. Concurrent work
can affect the counts; the observations do not identify allocation owners.
