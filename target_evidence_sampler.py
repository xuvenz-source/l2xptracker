"""Opt-in evidence-only sampler, owned by the existing chat capture thread.

No OCR, target timeline, archive mutation, or new background worker.
Sampling is intentionally sparse, not a continuous attribution trace.
"""
from datetime import datetime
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
                if gate.binding is not None:self.rebound=True
                if (self.rebound or halt.is_set() or not gate.accepts(revision)
                        or target!=self.target):return None
                return revision
        if current() is None:return False
        self.due=now+EVIDENCE_INTERVAL
        try:
            captured=(wall_stamp or (lambda:datetime.now().isoformat(timespec='microseconds')))()
            frame=guarded_target_capture(api,target,self.calibration,desktop,grab,current)
            if frame is None:return False
            # Serialize publication with pause/rebind; no screen access here.
            with gate.lock:
                if gate.binding is not None:self.rebound=True
                if self.rebound or halt.is_set() or not gate.accepts(revision):return False
                return self.evidence.record(captured,frame,self.calibration['name'])
        except Exception:
            return False
