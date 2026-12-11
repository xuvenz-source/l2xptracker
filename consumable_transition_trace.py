"""Opt-in bounded decision trace for short chat continuity failures.

No image, text, player name, persistent hash or wall-clock time is retained.
Anonymous row identities are assigned separately for each pair. Scores
describe candidate displacements, not proof that any reward was missed.
"""
from collections import deque, Counter
from threading import Lock
import math
import numpy as np
from chat_style import row_group

MAX_ROWS=16
MAX_PIXELS=300_000
PER_REASON=12
MIN_INTERVAL=2.0
PROBE_INTERVAL=.5
EDGE_PROBE_PIXELS=20
REASONS=('corrected','no_overlap','changed_zero','positive_with_consumable')


def row_identities(old,new):
    """Pair-local exact mask equality, preserving blank and repeated rows."""
    n=len(old)
    ids={}
    def encode(frame):
        result=[]
        for row in np.packbits(frame.reshape(n,-1),axis=1):
            key=row.tobytes()
            result.append(ids.setdefault(key,len(ids)))
        return result
    return encode(old),encode(new)


def overlap_scores(old,new):
    """Summaries of the actual fuzzy Dice candidate gates, not new decisions."""
    n=len(old);a=old.sum(axis=(1,2));b=new.sum(axis=(1,2))
    result=[]
    for shift in range(n-1):
        total=a[shift:]+b[:n-shift]
        active=total>24
        if int(active.sum())<2:continue
        common=(old[shift:]&new[:n-shift]).sum(axis=(1,2))
        dice=2*common[active]/total[active]
        result.append(dict(shift=shift,active_rows=int(active.sum()),
                           score=round(float(dice.mean()),6),
                           passing_fraction=round(float((dice>=.55).mean()),6)))
    return result


def left_edge_probe(old,new):
    """Comparison only: match the same row masks without the left UI strip.

    The 20-pixel probe reflects the observed 0.63.60 scrollbar crop.
    It is not a validated text boundary and must never drive capture.
    """
    if old.shape!=new.shape or new.ndim!=3 or new.shape[2]<100:return None
    width=EDGE_PROBE_PIXELS
    a,b=old[:,:,width:],new[:,:,width:]
    old_edge=old[:,:,:width].sum(axis=(1,2))
    new_edge=new[:,:,:width].sum(axis=(1,2))
    from consumable_overlap_audit import exact_hypotheses
    return dict(trimmed_left_pixels=width,
                old_removed_populations=[int(x) for x in old_edge],
                new_removed_populations=[int(x) for x in new_edge],
                exact_candidates=[list(x) for x in exact_hypotheses(a,b)],
                candidates=overlap_scores(a,b))


class ConsumableTransitionTrace:
    def __init__(self):
        self.lock=Lock()
        self.samples={reason:deque(maxlen=PER_REASON) for reason in REASONS}
        self.last={};self.last_probe={}
        self.counts=Counter();self.probe_counts=Counter()

    def observe(self,old,new,rows,colours,live_shift,effective_shift,now,interval=None):
        try:
            if (old.ndim!=3 or old.shape!=new.shape or old.dtype!=np.bool_
                    or new.dtype!=np.bool_ or not 3<=len(new)<=MAX_ROWS
                    or new.size>MAX_PIXELS or len(rows)!=len(new)
                    or not math.isfinite(now)):
                return
            reason=('corrected' if live_shift!=effective_shift else
                    'no_overlap' if effective_shift is None else
                    'changed_zero' if effective_shift==0 else 'positive_with_consumable')
            # Bound full sample construction separately from eligibility probes.
            # Unrelated changes must not consume the next two-second sample slot.
            # The single capture producer owns both clocks.
            if reason in self.last and now-self.last[reason]<MIN_INTERVAL:return
            if reason in self.last_probe and now-self.last_probe[reason]<PROBE_INTERVAL:return
            self.last_probe[reason]=now
            with self.lock:self.probe_counts['attempted']+=1
            if np.array_equal(old,new):
                with self.lock:self.probe_counts['unchanged_mask']+=1
                return
            groups=[row_group(row,colours) for row in rows]
            if ('consumable',) not in groups:
                with self.lock:self.probe_counts['no_exclusive_consumable']+=1
                return
            if reason=='positive_with_consumable' and ('consumable',) not in groups[-effective_shift:]:
                with self.lock:self.probe_counts['no_incoming_consumable']+=1
                return
            old_ids,new_ids=row_identities(old,new)
            sample=dict(old_ids=old_ids,new_ids=new_ids,
                        old_populations=[int(x) for x in old.sum(axis=(1,2))],
                        new_populations=[int(x) for x in new.sum(axis=(1,2))],
                        new_groups=[list(g) for g in groups],
                        live_shift=live_shift,effective_shift=effective_shift,
                        interval_ms=round(interval*1000,3) if type(interval) in (int,float)
                            and math.isfinite(interval) and 0<=interval<=60 else None,
                        candidates=overlap_scores(old,new),
                        left_edge_probe=left_edge_probe(old,new))
            self.last[reason]=now
            with self.lock:
                self.samples[reason].append(sample)
                self.counts[reason]+=1
                self.probe_counts['retained']+=1
        except Exception:
            with self.lock:self.counts['audit_errors']+=1

    def report(self):
        # Deep copy: callers may serialize/mutate outside the capture lock.
        from copy import deepcopy
        with self.lock:
            counts={reason:self.counts[reason] for reason in (*REASONS,'audit_errors')}
            samples={reason:deepcopy(list(values)) for reason,values in self.samples.items()}
            probes={name:self.probe_counts[name] for name in
                    ('attempted','unchanged_mask','no_exclusive_consumable','no_incoming_consumable','retained')}
        return dict(schema=3,scope='Opt-in continuous short-panel transitions containing an exclusive consumable hue. '
                    'Exact binary masks only, anonymous IDs local to each pair; no text or images. '
                    'Retained samples at most once per reason per two seconds, most recent 12 per reason. '
                    'Eligibility probes at most once per reason per 0.5 seconds when a sample slot is available. '
                    'Candidate scores are observations, not evidence of a specific number of missed uses. '
                    'The optional left-edge probe removes 20 columns only for comparison; not a validated text boundary or live decision.',
                    retained_limit=PER_REASON,counts=counts,samples=samples,eligibility_probes=probes)
