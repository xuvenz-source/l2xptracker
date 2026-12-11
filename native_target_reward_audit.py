"""Read-only timing audit of completed native target track evidence.

Chat timestamps are admission timestamps, not compositor time. Retained
events and witnessed tracks are both incomplete observations of the game.
Never return target names, reward amounts, absolute clocks or kill counts.
"""
from bisect import bisect_left,bisect_right
from collections import Counter
from datetime import datetime
import time
from native_region_scheduler import finite
from target_tracking import stamp

CLOCK_TOLERANCE=.25
AFTER_EMPTY=2.


class ReceiptClock:
    def __init__(self,clock=time.monotonic,wall=datetime.now):
        self.clock=clock;self.wall=wall;self.anchor=None;self.valid=True
        self.last=None

    def check(self):
        if not self.valid:return
        try:
            before=self.clock();wall=self.wall();after=self.clock()
            if (not finite(before) or not finite(after) or not 0<=after-before<=.05
                    or not isinstance(wall,datetime) or wall.tzinfo is not None
                    or self.last is not None and before<self.last):
                raise ValueError('Unstable clock')
            current=(before+after)/2
            if self.anchor is None:self.anchor=(current,wall)
            m,w=self.anchor
            if abs((wall-w).total_seconds()-(current-m))>CLOCK_TOLERANCE:
                raise ValueError('Clock shift')
            self.last=after
        except Exception:self.valid=False

    def snapshot(self):
        return self.anchor if self.valid else None


def correlate_native(track,origin,anchor,events):
    base=dict(scope='Timing evidence only; retained ledger and tracks are incomplete; no kill or reward assignment.',
              clock_tolerance_seconds=CLOCK_TOLERANCE,after_empty_seconds=AFTER_EMPTY)
    if anchor is None:return dict(base,status='clock_unavailable')
    if track['saturated']:return dict(base,status='transition_trace_saturated')
    windows=[]
    for row in track['changes']:
        if row['change']!='red_to_empty':continue
        start,end=row['start'],row['end']
        if (not finite(origin) or not finite(start) or not finite(end)
                or not 0<=start<end or end-start>.750001
                or type(row['before']) is not int or not 1<=row['before']<=150
                or type(row['after']) is not int or row['after']!=0):
            return dict(base,status='invalid_transition')
        windows.append((origin+start,origin+end,origin+end+AFTER_EMPTY))
    # Sorted, non-regressing window endpoints allow an event to affect a
    # contiguous range of windows. Count those ranges without retaining
    # the entire XP ledger or iterating each overlap individually.
    windows.sort()
    starts=[x[0]-CLOCK_TOLERANCE for x in windows]
    ends=[x[2]+CLOCK_TOLERANCE for x in windows]
    if any(a>b for a,b in zip(ends,ends[1:])):return dict(base,status='invalid_transition_order')
    n=len(windows);delta=[0]*(n+1);single=[None]*n
    mono,wall=anchor
    timed=0;untimed=0
    for e in events:
        if len(e)!=7:return dict(base,status='invalid_ledger')
        when,kind,actor,_,xp,sp,_=e
        if kind!='xp' or not isinstance(actor,str) or actor.casefold()!='you' or (xp is None and sp is None):continue
        try:point=mono+(stamp(when)-wall).total_seconds()
        except (ValueError,OverflowError):untimed+=1;continue
        timed+=1
        left=bisect_left(ends,point);right=bisect_right(starts,point)
        if left>=right:continue
        delta[left]+=1;delta[right]-=1
        if right-left==1:
            single[left]=(point,all(v is None or type(v) is int and v>=0 for v in (xp,sp)))
    counts=Counter();nearby=0
    for i,(start,end,upper) in enumerate(windows):
        nearby+=delta[i]
        if untimed:reason='untimed_competitor'
        elif nearby==0:reason='no_observed_reward'
        elif nearby>1:reason='competing_rewards'
        elif single[i] is None:reason='competing_transitions'
        else:
            point,valid=single[i]
            if not valid:reason='invalid_reward'
            elif not start+CLOCK_TOLERANCE<point<upper-CLOCK_TOLERANCE:
                reason='clock_boundary_uncertain'
            else:reason='unique_in_retained_subset'
        counts[reason]+=1
    return dict(base,status='evaluated',counts=dict(counts),
                transitions=n,personal_xp_events=timed+untimed,
                untimed_xp_events=untimed)


def completed_audit(app):
    plan=getattr(app,'native_region_plan',None)
    if (plan is None or getattr(app,'running',True) or getattr(app,'pending',True)
            or not getattr(app,'session_id',None)
            or getattr(plan,'session_id',None)!=app.session_id):return None
    evidence=getattr(plan,'completed_target_track',None)
    if evidence is None:return None
    return correlate_native(evidence['track'],evidence['origin'],evidence['anchor'],app.events)
