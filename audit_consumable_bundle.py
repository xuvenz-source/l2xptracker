"""Developer-only analysis of full diagnostic bundles; no game or OCR access.

Report observed counts and shadow comparisons, never estimated missed uses.
Each input is independent: overlapping exports must not be summed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile
from diagnostic_json import strict_loads

MAX_ARCHIVE=128*1024*1024
MAX_REPORT=16*1024*1024
MAX_MEMBERS=1024
REASONS=('corrected','no_overlap','changed_zero','positive_with_consumable')
OUTCOMES=('accepted_native','accepted_ocr','accepted_recovery','accepted_other',
          'review','other_output','no_output')
INTERVALS=('up_to_50ms','50_to_75ms','75_to_100ms','100_to_250ms','250_to_500ms','over_500ms')


def mapping(value):
    if not isinstance(value,dict):raise ValueError('Expected diagnostic object')
    return value


def count(value):
    if type(value) is not int or not 0<=value<=2**63-1:
        raise ValueError('Invalid diagnostic count')
    return value


def counts(data,keys):
    data=mapping(data)
    return {key:count(data[key]) if key in data else None for key in keys}


def total(values):
    return sum(values) if all(v is not None for v in values) else None


def summarize_flow(flow):
    flow=mapping(flow)
    schema=flow.get('schema')
    if type(schema) is not int or schema not in (1,2,3):
        raise ValueError('Unsupported flow schema')
    outcomes=counts(flow['outcomes'],OUTCOMES)
    intervals=counts(flow['intervals'],INTERVALS)
    capture=counts(flow['capture_decisions'],(
        'active_frames','stable_frames','no_overlap_frames','zero_shift_frames',
        'positive_shift_frames','incoming_row_candidates','queued_rows','dropped_rows',
        'queued_consumable_colour_rows','dropped_consumable_colour_rows',
        'queued_consumable_before_job_end','dropped_consumable_before_job_end'))
    accepted=total(list(outcomes.values())[:4])
    decisions=total(list(outcomes.values()))
    samples=total(list(intervals.values()))
    for key,expected in (('recognition_decisions',decisions),('interval_samples',samples)):
        if key in flow and expected is not None and count(flow[key])!=expected:
            raise ValueError('Inconsistent flow total: '+key)
    maximum=flow.get('max_interval_ms')
    if maximum is not None and (type(maximum) not in (int,float)
                               or not math.isfinite(maximum) or maximum<0):
        raise ValueError('Invalid interval maximum')
    return dict(schema=schema,capture=capture,outcomes=outcomes,
        observed_accepted=accepted,observed_decisions=decisions,
        intervals=intervals,interval_samples=samples,max_interval_ms=maximum,
        continuity_exclusions=counts(flow.get('continuity_exclusions',{}),(
            'baseline','unconfirmed_geometry','clipped_bottom','visibility_return',
            'prior_overlap_failure','rectangle_changed','alignment_sample','mask_context_changed',
            'resynchronised')))


def best_shifts(rows,n):
    if not isinstance(rows,list) or len(rows)>16:raise ValueError('Invalid candidate list')
    seen={}
    for row in rows:
        row=mapping(row);shift=count(row.get('shift'));score=row.get('score')
        if shift>=n-1 or shift in seen or type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
            raise ValueError('Invalid candidate shift or score')
        seen[shift]=score
    return sorted(k for k,v in seen.items() if v==max(seen.values())) if seen else []


def summarize_trace(trace):
    trace=mapping(trace);schema=trace.get('schema')
    if type(schema) is not int or schema not in (1,2,3):
        raise ValueError('Unsupported trace schema')
    samples=mapping(trace['samples']);observations=counts(trace['counts'],(*REASONS,'audit_errors'))
    result={}
    for reason in REASONS:
        rows=samples.get(reason,[])
        if not isinstance(rows,list) or len(rows)>12:raise ValueError('Invalid retained trace length')
        if observations[reason] is not None and len(rows)>observations[reason]:
            raise ValueError('Retained trace exceeds observation count')
        probe_count=changed=unique_positive=0
        for row in rows:
            row=mapping(row)
            ids=row.get('new_ids')
            if not isinstance(ids,list) or not 3<=len(ids)<=16:raise ValueError('Invalid trace row count')
            n=len(ids)
            original=best_shifts(row['candidates'],n)
            probe=row.get('left_edge_probe')
            if probe is None:continue
            trimmed=best_shifts(mapping(probe)['candidates'],n)
            probe_count+=1
            if original!=trimmed:changed+=1
            if len(trimmed)==1 and trimmed[0]>0 and trimmed!=original:unique_positive+=1
        result[reason]=dict(observed=observations[reason],retained=len(rows),
                            edge_probes=probe_count,best_shift_set_changed=changed,
                            different_unique_positive_best=unique_positive)
    return dict(schema=schema,reasons=result,audit_errors=observations['audit_errors'],
        eligibility_probes=counts(trace.get('eligibility_probes',{}),(
            'attempted','unchanged_mask','no_exclusive_consumable','no_incoming_consumable','retained')))


def summarize_report(report):
    report=mapping(report)
    return dict(flow=summarize_flow(report['consumable_flow']) if 'consumable_flow' in report else None,
        trace=summarize_trace(report['consumable_transition_trace']) if 'consumable_transition_trace' in report else None,
        scope='Observed diagnostic cohorts only; no physical consumption, recall or missed-use estimate. Edge scores are shadow comparisons, not capture decisions. Missing counters are null, not zero. Exports may overlap; do not sum them.')


def analyze_bundle(path):
    path=Path(path)
    if not 0<path.stat().st_size<=MAX_ARCHIVE:raise ValueError('Unsupported diagnostic archive size')
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            infos=archive.infolist()
            if len(infos)>MAX_MEMBERS:raise ValueError('Too many diagnostic members')
            matches=[i for i in infos if i.filename=='l2-tahoma-diagnostics.json']
            if len(matches)!=1:raise ValueError('Expected one full recognition report')
            info=matches[0]
            if info.is_dir() or info.flag_bits&1 or not 0<info.file_size<=MAX_REPORT:
                raise ValueError('Unsupported recognition report')
            with archive.open(info) as member:raw=member.read(MAX_REPORT+1)
            if len(raw)!=info.file_size or len(raw)>MAX_REPORT:raise ValueError('Report size mismatch')
    return dict(sha256=digest,**summarize_report(strict_loads(raw)))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundles',nargs='+',type=Path)
    args=parser.parse_args(argv)
    results=[];failed=False
    for path in args.bundles:
        try:results.append(analyze_bundle(path))
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,RuntimeError) as exc:
            results.append(dict(error=type(exc).__name__));failed=True
    print(json.dumps(dict(bundles=results),indent=2,allow_nan=False))
    return int(failed)


if __name__=='__main__':raise SystemExit(main())
