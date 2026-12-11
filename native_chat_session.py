"""Opt-in native session producer adapter for the existing OCR queue.

One owner thread, immutable calibration, existing OCR job format. No OCR,
session event interpretation, fallback to desktop, or native control on Tk.
"""
from collections import Counter
from datetime import datetime
from queue import Full
import time
from capture_lifecycle import CaptureLifecycle
from native_chat_shadow import NativeChatShadow, VALID_CONTEXTS
from native_context_audit import NativeContextAudit
from native_wrap_buffer import NativeWrapBuffer
from window_capture import MAX_AGE
from window_capture_test import observation_state
from chat_capture_cadence import capture_interval,BASE_INTERVAL

AUX_BUDGET_SECONDS=.04
AUX_QUEUE_HIGH=8


class NativeChatSession:
    def __init__(self,api,target,region,pitch,colours,halt,jobs,gate,*,
                 lifecycle=None,shadow=None,context=observation_state,
                 clock=time.monotonic,stamp=None,region_plan=None,evidence=None):
        self.api=api;self.target=target;self.region=dict(region)
        self.halt=halt;self.jobs=jobs;self.gate=gate
        self.clock=clock;self.context=context
        self.evidence=evidence;self.colours=dict(colours)
        self.flow=getattr(evidence,'consumable_flow',None)
        self.stamp=stamp or (lambda:datetime.now().isoformat(timespec='microseconds'))
        regions={'chat':self.region} if region_plan is None else region_plan.regions
        self.auxiliary=None;self.aux_before=None
        if region_plan is not None:
            from native_region_session import NativeRegionSession
            self.auxiliary=NativeRegionSession(region_plan,api,target,region,halt,gate,
                                               clock=clock,context=context)
        self.source=lifecycle if lifecycle is not None else CaptureLifecycle(
            api,target,regions,optional_regions=tuple(k for k in regions if k!='chat'),clock=clock)
        self.shadow=shadow if shadow is not None else NativeChatShadow(
            self.region,pitch,colours,deliver_rows=True,live_overlap=True,
            comparison_evidence=evidence is not None)
        self.wrap=NativeWrapBuffer(colours)
        self.revision=None;self.epoch=None;self.terminal=None;self.closed=False
        self.counts=Counter();self.last_poll=None;self.validated_frame=False
        self.aux_pressure=False;self.aux_started=None;self.last_comparison_at=-float('inf')
        self.context_audit=NativeContextAudit() if evidence is not None else None
        self.step_context=None;self.step_rows=0

    def _status(self,status):
        self.counts[status]+=1
        return status

    def _record(self,collector,method,*args):
        if collector is None:return
        try:getattr(collector,method)(*args)
        except Exception:self.counts['evidence_errors']+=1

    def _enqueue(self,batches):
        """Commit ordered admitted jobs, without blocking or replay on overflow."""
        for index,job in enumerate(batches):
            try:self.jobs.put_nowait(job)
            except Full:
                self.counts['dropped_rows']+=sum(len(rows) for _,rows in batches[index:])
                for _,rows in batches[index:]:self._record(self.flow,'observe_queue',rows,self.colours,False)
                return False
            self.counts['queued_rows']+=len(job[1])
            self._record(self.flow,'observe_queue',job[1],self.colours,True)
        return True

    def _flush_pending(self):
        return self._enqueue(self.wrap.flush())

    def _interrupt(self):
        self._flush_pending()
        self.shadow.fence.interrupt(self.clock())
        self.shadow.reset_rows()

    def _retire(self,status):
        self.terminal=status
        try:self._interrupt()
        finally:
            try:self.source.close()
            except Exception:self.terminal='stop_failed'
        return self._status(self.terminal)

    def _context(self):
        try:return self.context(self.api,self.target,self.region)
        except Exception:return 'uncertain'

    def _aux_yield(self):
        """Advisory backlog hysteresis; never block or remove chat jobs."""
        try:
            capacity=self.jobs.maxsize
            high=min(AUX_QUEUE_HIGH,max(1,(capacity+1)//2)) if capacity>0 else AUX_QUEUE_HIGH
            depth=self.jobs.qsize()
            if self.aux_pressure:
                if depth<=high//2:self.aux_pressure=False
            elif depth>=high:self.aux_pressure=True
            if self.aux_pressure:return 'backlog'
        except Exception:return 'queue_unknown'
        if self.halt.is_set():return 'halt'
        if self.aux_started is not None and self.clock()-self.aux_started>=AUX_BUDGET_SECONDS:
            return 'budget'
        return None

    def poll_interval(self):
        if not self.validated_frame or self.terminal or self.closed or self.halt.is_set():return BASE_INTERVAL
        try:
            alignment=self.shadow.alignment
            return capture_interval(len(self.shadow.old),configured=bool(self.colours),
                                    confirmed=bool(alignment and alignment[2]),clipped=False,
                                    backlog=self.jobs.qsize())
        except Exception:return BASE_INTERVAL

    def step(self):
        self.aux_before=None;self.aux_started=self.clock() if self.auxiliary is not None else None
        self.step_context=None;self.step_rows=0
        status=self._step()
        if self.context_audit is not None:
            self._record(self.context_audit,'observe',self.step_context,status,self.last_poll,
                         self.revision,self.validated_frame,self.step_rows,self.clock())
        aux=self.auxiliary
        if aux is not None and not aux.failed:
            try:
                reason=self._aux_yield()
                if status in ('queue_full','expired_before_queue','row_delivery_failed'):reason='chat_gap'
                if reason is not None:
                    self.counts['aux_yield_'+reason]+=1;aux.interrupt()
                elif (self.aux_before is not None and status in ('queued','no_rows','row_baseline',
                        'row_wait','row_gap')):
                    aux.advance(self.last_poll,self.revision,self.aux_before,should_yield=self._aux_yield)
                else:aux.interrupt()
            except Exception:aux.disable()
        return status

    def _step(self):
        """Poll once and enqueue ordered admitted OCR jobs; never block on queue.

        Caller handles status display, active time and final FIFO sentinel.
        A generation/revision or interruption changes the baseline, not
        already committed jobs from a valid prior capture.
        """
        self.validated_frame=False
        if self.terminal:return self._status(self.terminal)
        if self.closed or self.halt.is_set():return self._status('stopped')
        paused,rev,focus_only,target,region=self.gate.capture_context(self.target,self.region)
        if target!=self.target or region!=self.region:
            return self._retire('binding_changed')
        if rev!=self.revision:
            self._interrupt()
            self.revision=rev
        before=self._context()
        suspended=paused or (focus_only and before!='focused')
        if suspended:self._interrupt()
        elif self.auxiliary is not None and not self.auxiliary.failed and self._aux_yield() is None:
            try:self.aux_before=self.auxiliary.contexts()
            except Exception:self.auxiliary.disable()
        try:poll=self.source.poll(paused=suspended)
        except Exception:return self._retire('source_failed')
        self.last_poll=poll
        if self.source.terminal:
            return self._retire(self.source.terminal)
        if poll.epoch!=self.epoch:
            self._enqueue(self.wrap.reset_source())
            self.shadow.reset_source()
            self.epoch=poll.epoch
            self._interrupt()
            # Do not admit a frame received before this source reset.
            return self._status('source_baseline')
        if suspended:
            return self._status('paused' if paused else 'focus_wait')
        after=self._context()
        if before!=after or after not in VALID_CONTEXTS:
            self._interrupt()
            return self._status('context_wait')
        if poll.status not in ('frame','no_new_frame'):
            self._interrupt()
            return self._status(poll.status)
        try:
            delivery=self.shadow.observe(poll.batch,self.clock(),after)
        except Exception:return self._retire('row_error')
        # The recognition pass may outlast a foreground/context transition.
        if self._context()!=after:
            self._interrupt()
            return self._status('context_wait')
        # Check the exact revision even when no rows were found: otherwise a
        # pause/resume between samples could preserve an invalid baseline.
        with self.gate.lock:
            if self.halt.is_set() or not self.gate.accepts(rev):
                self._interrupt()
                return self._status('revision_discarded')
            # Attribution begins only after all three context checks and
            # the unchanged capture revision check; earlier exits stay unknown.
            self.step_context=after
            observation=self.shadow.last_observation
            if self.evidence is not None:
                measurement=self.shadow.last_measurement
                if measurement is not None:
                    self._record(self.evidence,'record_alignment',self.shadow.pitch,*measurement)
                comparison=getattr(self.shadow,'last_comparison',None)
                if isinstance(comparison,tuple) and self.clock()-self.last_comparison_at>=2.:
                    self.last_comparison_at=self.clock()
                    self._record(self.evidence,'record_native_comparison',*comparison)
                self.shadow.last_comparison=None
            if observation=='row_baseline':
                if not self._flush_pending():
                    self._interrupt()
                    return self._status('queue_full')
                return self._status('row_baseline')
            if observation=='delivery_failed':
                self._interrupt()
                return self._status('row_delivery_failed')
            if observation in ('unaligned','clipped','overlap_gap','expired','invalid','regression','context_reset','unavailable'):
                if not self._flush_pending():
                    self._interrupt()
                    return self._status('queue_full')
                return self._status('row_gap' if observation=='overlap_gap' else 'row_wait')
            # A tolerated zero shift admits no new rows and cannot preserve
            # an exact cross-frame wrapped-message witness.
            if observation=='stationary_tolerated' and not self._flush_pending():
                self._interrupt()
                return self._status('queue_full')
            self.validated_frame=(poll.status=='frame' and observation in ('valid','stationary_tolerated'))
            now=self.clock()
            if delivery is None:
                batches=self.wrap.expire(now)
            else:
                if not 0<=now-delivery.received_at<=MAX_AGE:
                    self.validated_frame=False
                    self._interrupt()
                    return self._status('expired_before_queue')
                # Previously admitted prefixes may be flushed or paired; only
                # the current revision can admit a new physical row.
                self.step_rows=len(delivery.rows)
                batches=self.wrap.observe(self.stamp(),now,delivery)
            queued_before=self.counts['queued_rows']
            if not self._enqueue(batches):
                self.validated_frame=False
                # Never commit a later held row after dropping earlier jobs.
                for _,rows in self.wrap.flush():
                    self.counts['dropped_rows']+=len(rows)
                    self._record(self.flow,'observe_queue',rows,self.colours,False)
                self._interrupt()
                return self._status('queue_full')
            if (self.evidence is not None and delivery is not None and self.counts['queued_rows']>queued_before
                    and poll.batch is not None):
                self._record(self.evidence,'frame',poll.batch.crops['chat'],self.shadow.alignment,self.shadow.pitch)
            return self._status('queued' if batches else 'no_rows')

    def close(self):
        if self.closed:
            if self.terminal=='stop_failed':raise RuntimeError('Native stop failed')
            return
        self.closed=True
        try:
            if self.auxiliary is not None:
                try:self.auxiliary.close()
                except Exception:
                    self.counts['aux_close_errors']+=1
            self._interrupt()
        finally:
            # Optional diagnostic or chat flush failure must never bypass
            # the owner's mandatory native stop attempt.
            try:self.source.close()
            except Exception:
                self.terminal='stop_failed'
                raise

    def report(self):
        result=dict(counts=dict(self.counts),terminal=self.terminal,
                    capture=self.source.report(),rows=self.shadow.report(),wrap=self.wrap.report())
        if self.auxiliary is not None:result['regions']=self.auxiliary.report()
        if self.context_audit is not None:result['chat_contexts']=self.context_audit.report()
        return result
