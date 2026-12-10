"""GUI-owned target capture orchestration for offline tests/replay.

Not scheduled by the application. A future owner supplies the cadence and
live eligibility token; this controller never drives the game or chat.
"""
from collections import Counter
from target_calibration import guarded_target_capture, validate_calibration, FIELDS
from target_capture import TargetCaptureWorker, _fresh
from target_tracking import TargetTimeline, canonical


class TargetCaptureLifecycle:
    def __init__(self, worker=None, evidence=None):
        self.worker=worker if worker is not None else TargetCaptureWorker()
        self.session=None
        self.evidence=evidence
        self.observed=False
        self.counts=Counter()

    def begin(self, session):
        if not isinstance(session,str) or not session.strip():
            raise ValueError('Missing target session identity')
        if self.session is not None:
            raise RuntimeError('Finish the current target session first')
        self.worker.interrupt()
        # Keep the single-flight worker slot, even if old OCR is running.
        self.worker.timeline=TargetTimeline()
        self.session=session
        self.observed=False
        self.counts.clear()
        if self.evidence is not None:self.evidence.clear()

    def interrupt(self, now):
        self.worker.interrupt()
        # A completed result may be discarded now, but a running one
        # retains its slot until a later sample or interruption drains it.
        self.worker.drain(None,now)

    def finish(self, now):
        self.interrupt(now)
        data=self.snapshot()
        self.session=None
        self.observed=False
        return data

    def snapshot(self):
        if self.session is None or not self.observed:
            return None
        return self.worker.timeline.archive_data()

    def diagnostics(self):
        return {k:self.counts[k] for k in ('samples','rejected','submitted',
                                             'busy_samples','confirmed','evidence_samples','evidence_errors')}

    def sample(self, api, target, calibration, desktop, grab, revision,
               clock, wall_stamp):
        """One caller-scheduled observation; no timer or queued screenshot.

        revision() must return an immutable eligibility token (or None)
        reflecting focus/pause/session/selection policy. clock is monotonic;
        wall_stamp supplies the same timestamp format as chat events.
        A current frame is compared with an in-flight crop BEFORE draining
        its result, so completed OCR cannot escape a newly seen target change.
        """
        if self.session is None:
            return False
        self.counts['samples']+=1
        try:
            started=clock()
            captured=canonical(wall_stamp())
            c=validate_calibration(calibration)
            policy=revision()
            if not c['enabled'] or policy is None or not _fresh(started,started):
                raise ValueError('Target capture unavailable')
            key=(self.session,target.hwnd,target.pid,target.title,target.window_class,
                 target.width,target.height,tuple(c['frame'][k] for k in FIELDS),
                 tuple(c['name'][k] for k in FIELDS),policy)
            def current():
                return key if revision()==policy and self.session==key[0] else None
            frame=guarded_target_capture(api,target,c,desktop,grab,current)
            now=clock()
            if frame is None or current()!=key or not _fresh(started,now):
                raise ValueError('Target capture rejected')
        except Exception:
            self.counts['rejected']+=1
            try:now=clock()
            except Exception:now=None
            self.interrupt(now)
            return False
        self.observed=True
        if self.evidence is not None:
            try:
                if self.evidence.record(captured,frame,c['name']):
                    self.counts['evidence_samples']+=1
                else:self.counts['evidence_errors']+=1
            except Exception:
                # Optional diagnostic collection must not alter attribution.
                self.counts['evidence_errors']+=1
        return self._observe_frame(key,captured,started,now,frame,c['name'],current,clock)

    def _observe_frame(self,key,captured,started,now,frame,region,current,clock):
        """Legacy single-flight OCR path; native research may override dispatch."""
        was_busy=self.worker.busy
        submitted=self.worker.submit(key,captured,started,now,frame,region)
        if submitted:self.counts['submitted']+=1
        if was_busy:self.counts['busy_samples']+=1
        # Only drain previously in-flight work here. Even synchronous test
        # readers cannot turn one captured frame into two observations.
        if was_busy and self.worker.drain(key,now):
            self.counts['confirmed']+=1
            return True
        return False
