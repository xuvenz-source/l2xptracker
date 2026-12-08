"""Caller-owned cadence gate; no Tk timer, capture thread or default cadence."""
import math
from collections import Counter
from target_tracking import MAX_GAP_SECONDS


def valid_clock(value):
    try:return type(value) in (int,float) and math.isfinite(value)
    except OverflowError:return False


class TargetSchedule:
    """Rate-limit optional target sampling independently of chat and HUD.

    The owner must call interrupt immediately at pause, rebind, stop, or
    loss of eligibility, even if the next scheduled poll is not due.
    No catch-up bursts. An eligible revision change invalidates the old
    worker before another sample; clocks cannot bridge discontinuities.
    """
    def __init__(self,owner,interval):
        if not valid_clock(interval) or not 0<interval<MAX_GAP_SECONDS:
            raise ValueError('Target sample interval outside continuity bounds')
        self.owner=owner
        self.interval=interval
        self.key=None
        self.last=None
        self.due=None
        self.counts=Counter()

    def interrupt(self,now):
        self.owner.interrupt(now)
        self.key=None
        # Keep the dispatch deadline across pause/rebind/error so rapid
        # eligibility changes cannot bypass the global sampling budget.
        self.counts['interruptions']+=1

    def poll(self,key,now,sample):
        """Return whether a sample was dispatched, not whether OCR accepted.

        sample() is provided by the capture owner and must independently
        recheck the current revision before and after its native capture.
        """
        if not valid_clock(now):
            self.interrupt(now);self.last=None;self.due=None
            self.counts['invalid_clock']+=1;return False
        if self.last is not None and now<self.last:
            self.interrupt(now);self.last=None;self.due=None
            self.counts['invalid_clock']+=1;return False
        if key is None:
            # Drain old work even while ineligible; never dispatch captures.
            if self.key is not None or self.owner.worker.busy:self.interrupt(now)
            self.last=now
            self.counts['ineligible']+=1
            return False
        if key!=self.key:
            self.interrupt(now)
            self.key=key
        elif self.last is not None and now-self.last>MAX_GAP_SECONDS:
            self.interrupt(now)
            self.key=key
        self.last=now
        if self.due is not None and now<self.due:
            self.counts['not_due']+=1;return False
        self.due=now+self.interval
        self.counts['dispatched']+=1
        try:sample()
        except Exception:
            self.interrupt(now)
            # A failing optional sampler must not disturb reward capture.
            self.counts['sample_errors']+=1
            return False
        return True

    def diagnostics(self):
        return {k:self.counts[k] for k in ('dispatched','not_due','ineligible',
            'interruptions','invalid_clock','sample_errors')}
