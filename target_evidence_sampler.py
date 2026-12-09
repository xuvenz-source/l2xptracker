"""Opt-in evidence-only sampler, owned by the existing chat capture thread.

No OCR, target timeline, archive mutation, or new background worker.
Sampling is intentionally sparse, not a continuous attribution trace.
"""
from datetime import datetime
from collections import Counter
import threading
from target_calibration import validate_calibration, matches_binding, guarded_target_capture
from target_evidence import TargetEvidence
from target_scheduler import valid_clock

EVIDENCE_INTERVAL=2.0


class TargetEvidenceSampler:
    def __init__(self,target,calibration):
        self.calibration=validate_calibration(calibration)
        binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
        if not self.calibration['enabled'] or not matches_binding(self.calibration,binding):
            raise ValueError('Target calibration does not match session')
        self.target=target
        self.evidence=TargetEvidence(diverse=True,preserve_frame_variants=True)
        self.due=None
        self.rebound=False
        self._lock=threading.Lock()
        self._counts=Counter()

    def _record(self,reason):
        with self._lock:self._counts[reason]+=1
        return reason=='accepted'

    def diagnostics(self):
        with self._lock:
            counts={k:self._counts[k] for k in ('attempts','accepted','guard_rejected',
                'policy_rejected','record_rejected','errors','rebound')}
        return dict(counts,interval_seconds=EVIDENCE_INTERVAL,retired=bool(counts['rebound']),
                    **self.evidence.summary())

    def _retire(self):
        if not self.rebound:
            self.rebound=True
            self._record('rebound')

    def ready(self,now):
        return not self.rebound and valid_clock(now) and (self.due is None or now>=self.due)

    def poll(self,api,target,desktop,grab,gate,halt,now,revision,wall_stamp=None):
        """Call only after a revision-accepted chat frame, outside gate.lock.

        Rebinding any area retires this sampler for the rest of the session.
        A new session may use the updated calibration. No capture is attempted
        while manually paused, stopped, or within the evidence rate limit.
        """
        if not self.ready(now):return False
        def current():
            with gate.lock:
                if gate.binding is not None:self._retire()
                if (self.rebound or halt.is_set() or not gate.accepts(revision)
                        or target!=self.target):return None
                return revision
        self.due=now+EVIDENCE_INTERVAL
        self._record('attempts')
        if current() is None:return self._record('policy_rejected')
        try:
            captured=(wall_stamp or (lambda:datetime.now().isoformat(timespec='microseconds')))()
            frame=guarded_target_capture(api,target,self.calibration,desktop,grab,current)
            if frame is None:return self._record('guard_rejected')
            # Prepare the owned bytes and exact identity without blocking
            # pause, policy changes or the UI thread. Recheck the same
            # revision immediately before publishing the prepared sample.
            prepared=self.evidence._prepare(captured,frame,self.calibration['name'])
            with gate.lock:
                if gate.binding is not None:self._retire()
                if self.rebound or halt.is_set() or not gate.accepts(revision):return self._record('policy_rejected')
                accepted=prepared is not None and self.evidence._publish(prepared)
                return self._record('accepted' if accepted else 'record_rejected')
        except Exception:
            return self._record('errors')


def prepare_target_sampler(target,calibration,requested):
    """Classify optional setup without exporting window identity or pixels."""
    if not requested:return None,'not_requested'
    if calibration is None:return None,'missing_calibration'
    try:c=validate_calibration(calibration)
    except (ValueError,TypeError):return None,'invalid_calibration'
    if not c['enabled']:return None,'calibration_disabled'
    try:
        binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
        if not matches_binding(c,binding):return None,'binding_mismatch'
    except (AttributeError,TypeError):return None,'binding_unavailable'
    return TargetEvidenceSampler(target,c),'configured'


def target_sampler_report(sampler,setup_state):
    """Explicit absence is distinct from a configured sampler with zero crops."""
    if sampler is None:return dict(setup_state=setup_state,retained=0)
    return dict(sampler.diagnostics(),setup_state=setup_state)

def target_status_text(sampler,setup_state,*,running=False,requested=False):
    """UI-only status: distinguish the next-session choice from retained data.

    Do not read the game, export names, or start a sampler to answer this.
    A stopped session may still have retained crops ready for export.
    """
    states={
        'not_requested':'Target evidence was not requested for this session.',
        'missing_calibration':'No saved target-frame calibration.',
        'invalid_calibration':'Saved target calibration is invalid. Recalibrate the target frame and name.',
        'calibration_disabled':'Saved target calibration is disabled.',
        'binding_mismatch':'Target calibration does not match the bound game window. Recalibrate.',
        'binding_unavailable':'No matching bound game window is available.',
        'setup_error':'Target evidence setup failed. Check application logs.',
        'session_preparation_failed':'Session preparation failed before target evidence could start.',
        'unsupported_channel':'Target-frame evidence is experimental only.',
        'poll_disabled_after_error':'Target evidence sampling was disabled after an error.',
    }
    if sampler is None:
        detail=states.get(setup_state,'No target evidence session has started yet.')
    else:
        report=sampler.diagnostics()
        state='Sampling configured' if running else 'Previous session'
        if report.get('retired'):state='Sampling retired after rebinding'
        if setup_state=='poll_disabled_after_error':state=states[setup_state]
        detail=(f"{state}: {report['retained']} retained target crops "
                f"({report['accepted']} accepted of {report['attempts']} attempts).")
        if report['guard_rejected']:detail+=f" Capture guard rejected {report['guard_rejected']}."
        if report['policy_rejected']:detail+=f" Policy rejected {report['policy_rejected']}."
        if report['record_rejected']:detail+=f" Invalid crop rejected {report['record_rejected']}."
        if report['errors']:detail+=f" Sampling errors: {report['errors']}."
        if running and not report['attempts']:
            detail+=' Waiting for an eligible chat capture.'
    return detail+'\n\nNext session: target evidence '+('enabled' if requested else 'disabled')+'. Changes apply at session start.'
