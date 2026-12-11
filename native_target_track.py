"""Conservative rendered target-track transition diagnostics.

Called only for distinct admitted, confirmed selected-name observations.
No numeric HP, individual enemy identity, kill or reward authority.
"""
from collections import Counter
from native_region_scheduler import finite,VALID_CONTEXTS
from target_bar_witness import TRACK_COLUMNS

LIMIT=2048
MAX_GAP=.75


def checked_columns(value):
    return value if type(value) is int and 0<=value<=TRACK_COLUMNS else None


class NativeTargetTrack:
    def __init__(self,*,limit=LIMIT):
        if type(limit) is not int or not 1<=limit<=LIMIT:raise ValueError('Invalid transition budget')
        self.limit=limit;self.counts=Counter();self.previous=None
        self.origin=None;self.changes=[];self.saturated=False

    def interrupt(self):
        self.previous=None

    def observe(self,received,context,columns):
        columns=checked_columns(columns)
        if not finite(received) or context not in VALID_CONTEXTS or columns is None:
            self.counts['unavailable']+=1;self.interrupt();return
        if self.origin is None:self.origin=received
        if received<self.origin:
            self.counts['clock_breaks']+=1;self.interrupt();return
        previous=self.previous
        self.previous=(received,context,columns)
        self.counts['witnessed']+=1
        self.counts['empty_track' if columns==0 else 'filled_track']+=1
        if previous is None:return
        start,before_context,before=previous
        if before_context!=context or not 0<received-start<=MAX_GAP:
            self.counts['discontinuities']+=1;return
        kind=('unchanged' if columns==before else 'red_to_empty' if columns==0 else
              'empty_to_red' if before==0 else 'increase' if columns>before else 'decrease')
        self.counts[kind]+=1
        if kind=='unchanged':return
        if len(self.changes)>=self.limit:
            self.saturated=True;self.counts['unretained_changes']+=1;return
        self.changes.append(dict(start=round(start-self.origin,6),
                                 end=round(received-self.origin,6),
                                 context=context,before=before,after=columns,change=kind))

    def reward_snapshot(self):
        return dict(saturated=self.saturated,changes=[dict(x) for x in self.changes
                    if x['change']=='red_to_empty'])

    def report(self):
        return dict(counts=dict(self.counts),changes=[dict(x) for x in self.changes],
                    saturated=self.saturated,limit=self.limit,
                    time_basis='seconds since first confirmed track witness',
                    scope='Rendered track transitions only; no numeric HP, enemy identity, kills or rewards.')
