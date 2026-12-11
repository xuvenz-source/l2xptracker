"""Read-only comparison of stationary RGB crops from two capture sources.

No reward authority. The desktop crop must be explicitly authorised and
unobstructed. Never use it as a replacement for unavailable window frames.
"""
from collections import Counter
import math
import numpy as np

MAX_BRACKET_SECONDS=.25


def compare_bracket(before,desktop,after,region,*,desktop_started,desktop_finished):
    """Only compare when fresh WGC frames bracket a stationary desktop read."""
    if before is None or after is None:return 'missing_frame',None
    if before.generation!=after.generation:return 'continuity_changed',None
    if before.sequence>=after.sequence or before.source_tick>=after.source_tick:
        return 'not_distinct',None
    times=(before.received_at,desktop_started,desktop_finished,after.received_at)
    if not all(math.isfinite(t) for t in times) or tuple(sorted(times))!=times:
        return 'not_bracketed',None
    if times[-1]-times[0]>MAX_BRACKET_SECONDS:return 'bracket_too_wide',None
    a=before.crops.get(region);b=after.crops.get(region)
    if any(not isinstance(v,np.ndarray) or v.dtype!=np.uint8 or
           v.ndim!=3 or v.shape[2]!=3 or not v.size for v in (a,desktop,b)):
        return 'invalid_format',None
    if a.shape!=b.shape or a.shape!=desktop.shape:return 'geometry_mismatch',None
    if not np.array_equal(a,b):return 'changing_window_crop',None
    difference=np.abs(a.astype(np.int16)-desktop.astype(np.int16))
    changed=int(np.count_nonzero(np.any(difference,axis=2)))
    return ('exact' if changed==0 else 'different'),dict(
        pixels=a.shape[0]*a.shape[1],different_pixels=changed,
        maximum_channel_delta=int(difference.max()),channel_delta_sum=int(difference.sum()))


class ParityAudit:
    def __init__(self):
        self.counts=Counter();self.pixels=0;self.different_pixels=0
        self.maximum_channel_delta=0;self.channel_delta_sum=0

    def observe(self,before,desktop,after,region,**times):
        reason,metrics=compare_bracket(before,desktop,after,region,**times)
        self.counts[reason]+=1
        if metrics is not None:
            self.pixels+=metrics['pixels']
            self.different_pixels+=metrics['different_pixels']
            self.maximum_channel_delta=max(self.maximum_channel_delta,metrics['maximum_channel_delta'])
            self.channel_delta_sum+=metrics['channel_delta_sum']
        return reason

    def report(self):
        return dict(scope='Stationary matching WGC crops bracketing a visible desktop sample by callback receipt time. Not simultaneous source timestamps or proof of correct game geometry.',
            counts=dict(self.counts),compared_pixels=self.pixels,
            different_pixels=self.different_pixels,
            maximum_channel_delta=self.maximum_channel_delta if self.pixels else None,
            mean_absolute_channel_delta=self.channel_delta_sum/(3*self.pixels) if self.pixels else None)
