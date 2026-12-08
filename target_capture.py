"""Offline worker adapter for a future calibrated target capture scheduler.

Only call submit with already validated client-relative capture pixels.
The capture owner must interrupt on window loss, selection, pause, target
or policy changes; changed crops submitted during OCR invalidate the result. No automatic polling here.
"""
import math,queue,threading
from target_tracking import TargetTimeline,canonical,clean_target,name_crop,read_target_name,MAX_GAP_SECONDS

def _fresh(capture_time,now):
    try:
        return (type(capture_time) in (int,float) and type(now) in (int,float)
                and math.isfinite(capture_time) and math.isfinite(now)
                and 0<=now-capture_time<=MAX_GAP_SECONDS)
    except (ValueError,OverflowError):
        return False


class TargetCaptureWorker:
    def __init__(self,timeline=None,reader=read_target_name):
        self.timeline=timeline if timeline is not None else TargetTimeline()
        self.reader=reader
        self.results=queue.SimpleQueue()
        self.busy=False;self.epoch=0;self.key=None;self.busy_identity=None

    def interrupt(self):
        self.epoch+=1;self.key=None;self.timeline.interrupt()
        # A running worker still owns its slot until drained.

    def drain(self,key,now):
        """Consume at most one worker result; never backfill stale contexts."""
        try:epoch,token,captured,started,name=self.results.get_nowait()
        except queue.Empty:return False
        self.busy=False;self.busy_identity=None
        if (key is None or token!=key or token!=self.key or epoch!=self.epoch
                or not _fresh(started,now)):
            self.interrupt();return False
        return self.timeline.observe(token,captured,name)

    def submit(self,key,captured,capture_time,now,rgb,region):
        """One fresh, owned name crop; no queue of raw screenshots."""
        if key is None or key!=self.key:
            self.interrupt()
            self.key=key
        if key is None or not _fresh(capture_time,now):
            self.interrupt();return False
        try:
            captured=canonical(captured)
            crop=name_crop(rgb,region)
        except (TypeError,ValueError,OverflowError):
            self.interrupt();return False
        if crop is None:
            self.interrupt();return False
        identity=(crop.shape,crop.tobytes())
        if self.busy:
            if identity!=self.busy_identity:self.interrupt()
            return False
        epoch=self.epoch;reader=self.reader
        self.busy=True;self.busy_identity=identity
        def work():
            try:name=clean_target(reader(crop))
            except Exception:name=None
            finally:self.results.put((epoch,key,captured,capture_time,name))
        try:threading.Thread(target=work,daemon=True).start()
        except Exception:
            self.busy=False;self.busy_identity=None;self.interrupt();return False
        return True
