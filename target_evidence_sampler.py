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
        self.evidence=TargetEvidence(diverse=True)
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
