"""Bounded selected-target continuity diagnostics from admitted native candidates.

Owner-thread only. Two distinct fresh observations confirm a selected name;
no inferred death, target absence, reward association or history mutation.
Retain a bounded completed interval trace in memory. Reports contain
relative interval times and contexts only, never target names.
"""
from collections import Counter
from native_region_scheduler import finite,VALID_CONTEXTS
from target_tracking import clean_target
from native_target_track import NativeTargetTrack
from window_capture import MAX_AGE

MAX_OBSERVATION_GAP=.75
MAX_INTERVALS=2048


class NativeTargetContinuity:
    def __init__(self,*,limit=MAX_INTERVALS):
        if type(limit) is not int or not 1<=limit<=MAX_INTERVALS:
            raise ValueError('Invalid interval budget')
        self.limit=limit;self.intervals=[];self.origin=None;self.saturated=False
        self.active_interval=None;self.track=NativeTargetTrack()
        self.counts=Counter();self.key=None;self.name=None
        self.last_token=None;self.last_received=None
        self.confirmed=False;self.confirmed_seconds=0.

    def interrupt(self):
        if self.name is not None:self.counts['interruptions']+=1
        self.key=None;self.name=None;self.last_received=None
        self.confirmed=False;self.active_interval=None
        self.track.interrupt()
        # Keep the dispatch high-water mark across pauses and gaps.
        # The scheduler's token is monotonic for the whole session.

    def observe(self,candidate,now):
        if candidate is None:
            self.interrupt();return False
        d=candidate.delivery
        if (d.group!='target' or not finite(now) or not finite(d.received_at)
                or not 0<=now-d.received_at<=MAX_AGE
                or type(d.token) is not int or d.token<=0
                or not isinstance(d.contexts,tuple) or len(d.contexts)!=1
                or d.contexts[0] not in VALID_CONTEXTS):
            self.counts['rejected']+=1;self.interrupt();return False
        if self.last_token is not None and d.token<=self.last_token:
            if d.token<self.last_token:
                self.counts['regressions']+=1;self.interrupt()
            return False
        self.last_token=d.token
        self.counts['observations']+=1
        if self.origin is None:self.origin=d.received_at
        if d.received_at<self.origin:
            self.counts['rejected']+=1;self.interrupt();return False
        key=(d.epoch,d.revision,d.generation,d.continuity,d.contexts)
        if (d.baseline or key!=self.key or self.last_received is not None
                and not 0<d.received_at-self.last_received<=MAX_OBSERVATION_GAP):
            self.interrupt()
        try:
            presence,raw=candidate.values
            name=clean_target(raw) if presence=='target' else None
        except (ValueError,TypeError):name=None
        if name is None:
            self.counts['unresolved']+=1;self.interrupt();return False
        if self.name!=name:
            if self.name is not None:self.counts['name_changes']+=1
            self.interrupt()
            self.name=name;self.key=key;self.last_received=d.received_at
            self.counts['pending']+=1
            return False
        if self.confirmed:
            self.confirmed_seconds+=d.received_at-self.last_received
            if self.active_interval is not None:
                self.active_interval['end']=d.received_at
                self.active_interval['observations']+=1
        else:
            self.confirmed=True
            self.counts['confirmed_intervals']+=1
            if len(self.intervals)<self.limit:
                self.active_interval=dict(name=name,start=d.received_at,end=d.received_at,
                                          context=d.contexts[0],observations=1)
                self.intervals.append(self.active_interval)
            else:
                self.saturated=True;self.counts['unretained_intervals']+=1
        self.last_received=d.received_at
        self.counts['confirmed_observations']+=1
        self.counts[d.contexts[0]+'_confirmed']+=1
        self.track.observe(d.received_at,d.contexts[0],candidate.target_columns)
        return True

    def snapshot(self):
        """Detached local interval record; never pass to the archive or report."""
        return dict(intervals=[dict(x) for x in self.intervals],saturated=self.saturated,
                    origin=self.origin)

    def report(self):
        # Only elapsed times, never absolute capture clocks or target names.
        trace=[dict(start=round(x['start']-self.origin,6),end=round(x['end']-self.origin,6),
                    context=x['context'],observations=x['observations']) for x in self.intervals]
        return dict(counts=dict(self.counts),track=self.track.report(),trace=dict(intervals=trace,saturated=self.saturated,
                    limit=self.limit,time_basis='seconds since first admitted target observation'),
                    confirmed_seconds=round(self.confirmed_seconds,6),
                    max_observation_gap=MAX_OBSERVATION_GAP,
                    scope='Selected target continuity only; no kills or reward attribution.')
