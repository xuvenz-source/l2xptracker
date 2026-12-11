"""Opt-in native session producer. Same worker FIFO/completion contract as desktop.

No Tk calls, no desktop fallback. Scalar diagnostics published only after
the owner has closed the source. Timing covers fresh validated chat frames.
"""
import time
from native_chat_session import NativeChatSession
from window_focus import Windows
from worker_lifecycle import signal_end
from diagnostics import diagnostic
from performance_stats import performance
from window_capture import MAX_AGE

POLL_INTERVAL=.05
ACTIVE=frozenset(('queued','no_rows'))
GAPS=frozenset(('window_unavailable','stalled','source_closed','read_failed',
                'sequence_regression','context_wait','expired_before_queue',
                'revision_discarded','queue_full','source_baseline','row_gap','row_wait',
                'row_baseline','row_delivery_failed'))


def run_native_session(app,target,region,pitch,halt,jobs,gate,*,
                       api_factory=Windows,session_factory=NativeChatSession,
                       clock=time.monotonic,wait=None):
    session=None;last_state=None;last_active=None;last_revision=None
    interrupted=False;terminal=None;reported_drops=0
    wait=halt.wait if wait is None else wait
    def account_drops():
        nonlocal reported_drops
        dropped=session.counts.get('dropped_rows',0)-reported_drops
        if dropped>0:
            performance.record_drop(dropped)
            reported_drops+=dropped
        return dropped>0
    def state(value):
        nonlocal last_state
        if value!=last_state:
            app.inbox.put(('capture_state',value));last_state=value
    try:
        plan=getattr(app,'native_region_plan',None)
        options={'region_plan':plan} if plan is not None else {}
        session=session_factory(api_factory(),target,region,pitch,
                                app.session_colours,halt,jobs,gate,clock=clock,**options)
        app.inbox.put(('status','Experimental background chat capture — waiting for a fresh baseline.'))
        while not halt.is_set():
            tick=clock()
            status=session.step()
            if session.terminal:
                terminal=session.terminal
                app.inbox.put(('gap','Native capture stopped: '+terminal+'. No desktop fallback.'))
                halt.set();break
            now=clock()
            poll=session.last_poll
            # A duplicate/no-frame poll must not advance time forever.
            # Recheck revision while accounting, independently of the queue.
            with gate.lock:
                active=(status in ACTIVE and session.validated_frame is True and poll is not None and poll.status=='frame'
                        and poll.batch is not None and 0<=now-poll.batch.received_at<=MAX_AGE
                        and not halt.is_set() and gate.accepts(session.revision))
                if active:
                    received=poll.batch.received_at
                    if last_active is not None and last_revision==session.revision:
                        elapsed=received-last_active
                        if 0<=elapsed<=MAX_AGE:app.active_seconds+=elapsed
                    last_active=received;last_revision=session.revision
                elif status not in ACTIVE or last_revision!=session.revision or (
                        poll is not None and poll.status=='frame') or (
                        last_active is not None and now-last_active>MAX_AGE):
                    last_active=None
            lost=account_drops()
            if status=='queue_full' or lost:
                if not interrupted:
                    app.inbox.put(('gap','Native chat OCR backlog full; physical rows dropped.'))
                interrupted=True
            elif status in GAPS and not interrupted:
                if last_state in ('CHAT READY','SESSION ACTIVE'):
                    app.inbox.put(('gap','Native chat continuity interrupted; a fresh baseline is required. Rewards may have been missed.'))
                interrupted=True
            if active:
                interrupted=False
                state('SESSION ACTIVE' if session.counts.get('queued_rows',0) else 'CHAT READY')
            elif status not in ACTIVE or (poll is not None and poll.status=='frame') or last_active is None:
                state('WAITING FOR CHAT')
            performance.observe_queue(jobs.qsize())
            wait(max(0.,POLL_INTERVAL-(clock()-tick)))
    except Exception:
        terminal='worker_error';halt.set()
        diagnostic('Native chat producer failed',exc_info=True)
        app.inbox.put(('gap','Native chat capture stopped unexpectedly. No desktop fallback.'))
    finally:
        try:
            if session is not None:
                try:session.close()
                except Exception:
                    terminal='stop_failed';app.native_capture_stop_failed=True
                    app.inbox.put(('gap','Native capture did not stop cleanly. Restart the tracker.'))
                finally:
                    if account_drops():
                        app.inbox.put(('gap','Native chat OCR backlog full during shutdown; physical rows dropped.'))
                    try:app.native_chat_report=dict(session.report(),worker_terminal=terminal)
                    except Exception:diagnostic('Native capture report failed',exc_info=True)
        finally:
            try:signal_end(jobs,getattr(app,'ocr_exited',None))
            finally:app.inbox.put(('done','capture'))
