"""Single-owner recovery controller for an explicitly calibrated native source.

No rebinding, desktop fallback, background thread creation or reward events.
Caller owns polling and shutdown; never invoke on the Tk thread.
"""
from collections import Counter
from dataclasses import dataclass
import time
from window_capture import WindowCapture, target_geometry

RETRY_DELAY=1.0
STALL_TIMEOUT=2.0
MAX_STARTS=4  # Initial source plus three consecutive fault-driven replacements.
STABLE_SECONDS=30.


@dataclass(frozen=True)
class CapturePoll:
    status:str
    epoch:int
    batch:object=None


class CaptureLifecycle:
    def __init__(self,api,target,regions,*,optional_regions=(),factory=WindowCapture,
                 available=target_geometry,clock=time.monotonic):
        self.api=api;self.target=target
        self.regions={k:dict(v) for k,v in regions.items()}
        self.optional=tuple(optional_regions)
        self.factory=factory;self.available=available;self.clock=clock
        self.source=None;self.epoch=0;self.starts=0;self.retry_at=0.
        self.last_fresh=None;self.last_sequence=None
        self.faults=0;self.stable_since=None
        self.terminal=None;self.closed=False
        self.counts=Counter();self.retired=Counter()

    def _result(self,status,batch=None):
        self.counts[status]+=1
        return CapturePoll(status,self.epoch,batch)

    def _stop(self):
        source=self.source
        if source is None:return True
        try:source.stop()
        except Exception:
            self.terminal='stop_failed'
            return False
        self.source=None
        try:self.retired.update({k:v for k,v in source.buffer.report().items()
                                 if type(v) is int and v>=0})
        except Exception:self.counts['report_error']+=1
        self.last_sequence=None;self.last_fresh=None;self.stable_since=None
        return True

    def _retire(self,now,reason):
        if not self._stop():return self._result('stop_failed')
        self.retry_at=now+RETRY_DELAY
        self.counts['retired_'+reason]+=1
        if reason!='paused':self.faults+=1
        return self._result(reason)

    def poll(self,*,paused=False):
        if self.terminal:return self._result(self.terminal)
        if self.closed:return self._result('closed')
        now=self.clock()
        if paused:
            if self.source is not None:return self._retire(now,'paused')
            return self._result('paused')
        try:valid=self.available(self.api,self.target) is not None
        except Exception:valid=False
        if not valid:
            if self.source is not None:return self._retire(now,'window_unavailable')
            return self._result('window_unavailable')
        if self.source is None:
            if now<self.retry_at:return self._result('retry_wait')
            if self.faults>=MAX_STARTS:
                self.terminal='retry_exhausted'
                return self._result(self.terminal)
            self.starts+=1
            try:
                self.source=self.factory(self.api,self.target,self.regions,
                                         optional_regions=self.optional)
                self.source.start()
            except Exception:
                # A failed native start can be ambiguous. No automatic
                # restart even if the available cleanup call succeeds.
                if self._stop():self.terminal='start_failed'
                return self._result(self.terminal)
            self.epoch+=1
            self.last_fresh=self.clock()
            self.counts['starts']+=1
        try:
            batch=self.source.read()
            closed=self.source.buffer.closed
        except Exception:return self._retire(self.clock(),'read_failed')
        if closed:return self._retire(self.clock(),'source_closed')
        now=self.clock()
        if batch is not None:
            if self.last_sequence is None or batch.sequence>self.last_sequence:
                if self.stable_since is None or now-self.last_fresh>0.5:
                    self.stable_since=now
                if self.faults and now-self.stable_since>=STABLE_SECONDS:
                    self.faults=0;self.counts['fault_budget_resets']+=1
                self.last_sequence=batch.sequence;self.last_fresh=now
                return self._result('frame',batch)
            if batch.sequence<self.last_sequence:
                return self._retire(now,'sequence_regression')
        if now-self.last_fresh>=STALL_TIMEOUT:
            return self._retire(now,'stalled')
        return self._result('no_new_frame')

    def close(self):
        self.closed=True
        if self.terminal=='stop_failed' or not self._stop():
            raise RuntimeError('Native capture stop failed; restart required')

    def report(self):
        counts=Counter(self.retired)
        if self.source is not None:
            try:counts.update({k:v for k,v in self.source.buffer.report().items()
                               if type(v) is int and v>=0})
            except Exception:pass
        return dict(source=dict(counts,closed=self.closed and self.source is None),
                    lifecycle=dict(counts=dict(self.counts),epochs=self.epoch,
                                   start_attempts=self.starts,consecutive_faults=self.faults,
                                   fault_limit=MAX_STARTS,terminal=self.terminal))
