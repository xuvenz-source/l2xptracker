"""Caller-scheduled offline native target lifecycle, with no OCR worker.

Shares guarded capture, calibration, session and evidence handling with the
existing lifecycle. Never install a timer or publish target history here.
"""
from target_capture import _fresh
from target_lifecycle import TargetCaptureLifecycle
from target_frame_candidate import frame_candidate
from target_tracking import clean_target,MAX_GAP_SECONDS


class NativeTargetLifecycle(TargetCaptureLifecycle):
    def __init__(self,evidence=None,*,_reader=frame_candidate):
        super().__init__(evidence=evidence)
        self._reader=_reader
        self._last_started=None

    def begin(self,session):
        super().begin(session)
        self._last_started=None

    def interrupt(self,now):
        super().interrupt(now)
        self._last_started=None

    def diagnostics(self):
        return dict(super().diagnostics(),**{k:self.counts[k] for k in (
            'native_attempts','native_candidates','native_unwitnessed',
            'native_name_abstentions','native_errors','native_stale','native_clock_breaks')})

    def _observe_frame(self,key,captured,started,now,frame,region,current,clock):
        # A slow optional evidence snapshot must not let an invalidated
        # capture enter the native reader or timeline.
        def eligible():
            return current()==key and _fresh(started,clock())
        try:
            if not eligible():raise ValueError('Stale target capture')
            previous=self._last_started
            if previous is not None:
                if started<=previous:
                    self.counts['native_clock_breaks']+=1
                    raise ValueError('Non-increasing capture clock')
                if started-previous>MAX_GAP_SECONDS:
                    self.counts['native_clock_breaks']+=1
                    self.interrupt(now)
            self._last_started=started
        except Exception:
            self.counts['native_stale']+=1;self.interrupt(now);return False
        self.counts['native_attempts']+=1
        try:
            result=self._reader(frame,region)
            presence=result['presence'];reason=result['name_reason']
            if presence not in ('target','unknown') or not isinstance(reason,str):
                raise ValueError('Invalid native candidate result')
            name=clean_target(result['name']) if presence=='target' and reason=='candidate' else None
        except Exception:
            self.counts['native_errors']+=1;self.interrupt(now);return False
        try:
            if not eligible():raise ValueError('Stale native result')
        except Exception:
            self.counts['native_stale']+=1;self.interrupt(now);return False
        if name is None:
            self.counts['native_unwitnessed' if presence!='target' else 'native_name_abstentions']+=1
        else:self.counts['native_candidates']+=1
        # Only the current capture can contribute one observation. Neither
        # an empty bar nor a missing icon implies an enemy death.
        if self.worker.timeline.observe(key,captured,name):
            self.counts['confirmed']+=1
            return True
        return False
