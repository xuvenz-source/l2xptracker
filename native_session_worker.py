"""Opt-in native session producer. Same worker FIFO/completion contract as desktop.

No Tk calls, no desktop fallback. Opt-in detached scalar snapshots are
published by the owner periodically and finalized after source shutdown.
Timing covers fresh validated chat frames.
"""
import time
from copy import deepcopy
from native_chat_session import NativeChatSession
from window_focus import Windows
from worker_lifecycle import signal_end
from diagnostics import diagnostic
from performance_stats import performance
from window_capture import MAX_AGE

POLL_INTERVAL=.05
LIVE_REPORT_INTERVAL=5.
WAIT_REASONS={
    'source_baseline':'Waiting for a fresh native source frame.',
    'row_baseline':'Waiting for new chat lines after baseline.',
    'row_wait':'Chat alignment, clipping or frame freshness not verified.',
    'row_gap':'Chat row overlap not verified; resynchronising.',
    'context_wait':'Window context uncertain; waiting for stable capture.',
    'focus_wait':'Focus pause enabled; focus the game window.',
    'window_unavailable':'Game window unavailable; restore the bound client.',
    'stalled':'Native frame delivery stalled; recovering.',
    'retry_wait':'Waiting to restart native capture.',
    'queue_full':'Chat recognition backlog full.',
    'expired_before_queue':'Native frame expired before chat delivery.',
    'row_delivery_failed':'Native row delivery failed.',
}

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
    last_reason=None;last_reason_at=-float('inf')
    last_report_at=-float('inf')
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
        evidence=getattr(app,'ocr_evidence',None)
        if evidence is not None:options['evidence']=evidence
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
            # Fixed, rate-limited explanations; never expose frame content.
            if active:
                if last_reason is not None:
                    app.inbox.put(('status','Experimental background capture — chat frames validated.'))
                last_reason=None
            elif status in WAIT_REASONS and status!=last_reason and now-last_reason_at>=1.:
                app.inbox.put(('status','Background capture: '+WAIT_REASONS[status]))
                last_reason=status;last_reason_at=now
            if evidence is not None and now-last_report_at>=LIVE_REPORT_INTERVAL:
                last_report_at=now
                try:
                    # Owner thread only; publish a detached snapshot in one
                    # assignment. Never call source/region owners from Tk.
                    app.native_chat_report=dict(deepcopy(session.report()),
                                                worker_terminal=None,report_phase='live')
                except Exception:diagnostic('Native live report failed',exc_info=True)
            performance.observe_queue(jobs.qsize())
            interval=session.poll_interval() if active and callable(getattr(session,'poll_interval',None)) else POLL_INTERVAL
            if type(interval) not in (int,float) or not 1/30<=interval<=POLL_INTERVAL:interval=POLL_INTERVAL
            wait(max(0.,interval-(clock()-tick)))
    except Exception:
        terminal='worker_error';halt.set()
        if session is None:
            app.native_chat_report=dict(worker_terminal=terminal,initialization_failed=True,counts={},report_phase='final')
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
                    try:app.native_chat_report=dict(session.report(),worker_terminal=terminal,report_phase='final')
                    except Exception:diagnostic('Native capture report failed',exc_info=True)
        finally:
            try:signal_end(jobs,getattr(app,'ocr_exited',None))
            finally:app.inbox.put(('done','capture'))
