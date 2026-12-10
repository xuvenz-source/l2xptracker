"""Offline temporal continuity replay; no target presence or kill authority."""
from collections import Counter
from target_tracking import TargetTimeline,clean_target,stamp,MAX_GAP_SECONDS

def compare_timeline(samples,details,*,field='actual'):
    """Replay capture order, never sort or interpolate across unavailable frames.

    Independent labels score the output only. Unlabelled frames break both
    comparison timelines; no candidate is manufactured from a label.
    """
    indexed={row['id']:row for row in details}
    if len(indexed)!=len(details):raise ValueError('Duplicate replay detail')
    actual=TargetTimeline();expected=TargetTimeline()
    counts=Counter();last=None;last_id=None;last_geometry=None;last_visual=None
    for meta,_ in samples:
        ident=meta['id'];captured=meta['captured'];time=stamp(captured)
        geometry=(meta['width'],meta['height'],tuple(sorted(meta['name'].items())))
        discontinuity=(last is not None and (time<=last or
                       (time-last).total_seconds()>MAX_GAP_SECONDS or
                       ident!=last_id+1 or geometry!=last_geometry))
        if discontinuity:
            actual.interrupt();expected.interrupt();last_visual=None
            counts['discontinuities']+=1
        last,last_id,last_geometry=time,ident,geometry
        row=indexed.get(ident)
        if row is None:
            actual.interrupt();expected.interrupt();last_visual=None
            counts['unlabelled']+=1
            continue
        candidate=clean_target(row.get(field))
        truth=clean_target(row.get('expected')) if row['state']=='target' else None
        confirmed=actual.observe(geometry,captured,candidate)
        reference=expected.observe(geometry,captured,truth)
        if confirmed:
            counts['correct_confirmation' if reference and candidate==truth else 'false_confirmation']+=1
        elif reference:counts['missed_confirmation']+=1
        else:counts['unconfirmed_control']+=1
        # Empty red geometry is a visual observation only. A name read
        # with no red witness must not force a timeline interruption.
        bar=row.get('raw_bar_status')
        visual=('named_red' if candidate and bar=='anchored_red_witness' else
                'named_no_red' if candidate and bar=='no_red_witness' else
                'no_name_read' if candidate is None else 'named_bar_unavailable')
        if last_visual is not None and last_visual!=visual:
            counts[last_visual+'_to_'+visual]+=1
        last_visual=visual
    return dict(counts=dict(counts),candidate_spans=actual.snapshot(),reference_spans=expected.snapshot(),
                scope='Offline confirmed name intervals; no live presence, kill, or loot attribution.')
