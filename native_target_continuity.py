"""Bounded selected-target continuity diagnostics from admitted native candidates.

Owner-thread only. Two distinct fresh observations confirm a selected name;
no inferred death, target absence, reward association or history mutation.
Report counters and durations only; retain at most one current name.
"""
from collections import Counter
from native_region_scheduler import finite
from target_tracking import clean_target
from window_capture import MAX_AGE

MAX_OBSERVATION_GAP=.75


class NativeTargetContinuity:
    def __init__(self):
        self.counts=Counter();self.key=None;self.name=None
        self.last_token=None;self.last_received=None
        self.confirmed=False;self.confirmed_seconds=0.

    def interrupt(self):
        if self.name is not None:self.counts['interruptions']+=1
        self.key=None;self.name=None;self.last_received=None
        self.confirmed=False
        # Keep the dispatch high-water mark across pauses and gaps.
        # The scheduler's token is monotonic for the whole session.

    def observe(self,candidate,now):
        if candidate is None:
            self.interrupt();return False
        d=candidate.delivery
        if (d.group!='target' or not finite(now) or not finite(d.received_at)
                or not 0<=now-d.received_at<=MAX_AGE
                or type(d.token) is not int or d.token<=0):
            self.counts['rejected']+=1;self.interrupt();return False
        if self.last_token is not None and d.token<=self.last_token:
            if d.token<self.last_token:
                self.counts['regressions']+=1;self.interrupt()
            return False
        self.last_token=d.token
        self.counts['observations']+=1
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
        else:
            self.confirmed=True
            self.counts['confirmed_intervals']+=1
        self.last_received=d.received_at
        self.counts['confirmed_observations']+=1
        self.counts[d.contexts[0]+'_confirmed']+=1
        return True

    def report(self):
        return dict(counts=dict(self.counts),
                    confirmed_seconds=round(self.confirmed_seconds,6),
                    max_observation_gap=MAX_OBSERVATION_GAP,
                    scope='Selected target continuity only; no kills or reward attribution.')
