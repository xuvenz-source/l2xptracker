"""Read-only capture trial controller; no reward pipeline, screenshot or disk writes."""
import importlib.util
import queue
import threading
import time
from collections import Counter
from copy import deepcopy
import numpy as np

DURATION=20.
POLL_INTERVAL=.05


def dependency_available():
    try:return importlib.util.find_spec('windows_capture') is not None
    except (ImportError,ValueError):return False


def eligible(app):
    if any(getattr(app,key,False) for key in
           ('running','pending','selecting','closing','update_busy',
            'diagnostic_export_busy','reset_request','native_capture_stop_failed')):return False
    if getattr(getattr(app,'item_library_page',None),'installing',False) is True:return False
    lock=getattr(app,'archive_backup_lock',None)
    return lock is None or not lock.locked()


def observation_state(api,target,region):
    """Classify the desktop context at polling time, not compositor time.

    A failed conservative overlap check is suspected obstruction, not
    proof of occlusion by an opaque window.
    """
    try:
        h=target.hwnd
        if not api.usable(h) or api.pid(h)!=target.pid:return 'unavailable'
        geo=api.geometry(h)
        if geo is None or geo[2:]!=(target.width,target.height):return 'unavailable'
        x,y,_,_=geo
        rect=dict(region,left=x+region['left'],top=y+region['top'])
        focused=api.foreground()==h
        clear=api.region_clear(h,rect)
        if (api.foreground()==h)!=focused:return 'uncertain'
        if focused:return 'focused' if clear else 'uncertain'
        return 'background_visible' if clear else 'background_obstructed'
    except Exception:return 'uncertain'


def observation_states(api,target,regions,*,context=observation_state):
    """Coherent auxiliary-region context snapshot, no cross-poll cache.

    Custom or older API implementations retain independent checks. A
    failed native batch scan is never interpreted as actual obstruction.
    """
    if not regions:return {}
    if context is not observation_state or not callable(getattr(type(api),'regions_clear',None)):
        out={}
        for name,region in regions.items():
            try:out[name]=context(api,target,region)
            except Exception:out[name]='uncertain'
        return out
    uncertain=dict.fromkeys(regions,'uncertain')
    try:
        h=target.hwnd
        if not api.usable(h) or api.pid(h)!=target.pid:
            return dict.fromkeys(regions,'unavailable')
        geo=api.geometry(h)
        if geo is None or geo[2:]!=(target.width,target.height):
            return dict.fromkeys(regions,'unavailable')
        focused=api.foreground()==h
        x,y,w,height=geo
        rects={}
        for name,r in regions.items():
            l,t,rw,rh=(r[k] for k in ('left','top','width','height'))
            if (any(type(v) is not int for v in (l,t,rw,rh)) or min(l,t)<0
                    or min(rw,rh)<=0 or l+rw>w or t+rh>height):
                continue
            rects[name]=dict(left=x+l,top=y+t,width=rw,height=rh)
        clear=api.regions_clear(h,rects)
        if (not api.usable(h) or api.pid(h)!=target.pid or api.geometry(h)!=geo
                or (api.foreground()==h)!=focused):
            return uncertain
        if (not isinstance(clear,dict) or set(clear)!=set(rects)
                or any(type(v) is not bool for v in clear.values())):
            return uncertain
        for name,visible in clear.items():
            uncertain[name]=('focused' if visible else 'uncertain') if focused else (
                'background_visible' if visible else 'background_obstructed')
        return uncertain
    except Exception:return uncertain


def capture_trial(api,target,region,halt,publish,*,source_factory=None,duration=DURATION,
                  clock=time.monotonic,wait=None):
    """Worker-only trial; publish immutable scalar summaries, never pixels."""
    from window_capture import WindowCapture
    factory=WindowCapture if source_factory is None else source_factory
    wait=halt.wait if wait is None else wait
    counts=Counter();sequence=0;previous=None;previous_generation=None;previous_state=None
    start=clock();last_publish=start
    source=factory(api,target,{'chat':dict(region)})
    error=None
    try:
        source.start()
        while not halt.is_set() and clock()-start<duration:
            before=observation_state(api,target,region)
            batch=source.read(after=sequence)
            if batch is not None:
                after=observation_state(api,target,region)
                state=before if before==after else 'uncertain'
                counts[state+'_fresh']+=1
                if sequence:counts['superseded']+=max(0,batch.sequence-sequence-1)
                pixels=batch.crops['chat']
                if previous_generation==batch.generation and previous is not None:
                    if state!=previous_state:counts['context_changes']+=1
                    elif state not in ('uncertain','unavailable') and not np.array_equal(pixels,previous):
                        counts[state+'_changed']+=1
                elif previous_generation is not None:counts['continuity_changes']+=1
                previous=pixels;previous_generation=batch.generation;sequence=batch.sequence
                previous_state=state
            elif before!=previous_state:
                # An observed context change between deliveries invalidates
                # the previous comparison even if it changes back later.
                previous=None;previous_state=None
            if source.buffer.closed:
                error='source_closed';break
            now=clock()
            if now-last_publish>=.25:
                publish(dict(counts),max(0.,duration-(now-start)))
                last_publish=now
            wait(POLL_INTERVAL)
    except Exception:
        error='capture_failed'
    finally:
        # Close on the worker, never block Tk on a native join.
        try:source.stop()
        except Exception:error='stop_failed'
    return dict(counts=dict(counts),source=source.buffer.report(),error=error,
                cancelled=halt.is_set())


class TrialController:
    """Single worker, bounded latest progress, one final result."""
    def __init__(self,*,runner=capture_trial,thread_factory=threading.Thread):
        self.runner=runner;self.thread_factory=thread_factory
        self.halt=threading.Event();self.thread=None;self.result=None;self.failed_stop=False
        self.progress=queue.Queue(maxsize=1);self.finished=queue.Queue(maxsize=1)

    @property
    def busy(self):return self.thread is not None

    def publish(self,counts,remaining):
        try:self.progress.get_nowait()
        except queue.Empty:pass
        self.progress.put_nowait((dict(counts),remaining))

    def start(self,api,target,region,*,runner=None):
        if self.busy or self.failed_stop:raise RuntimeError('Capture test already active or requires restart')
        region=deepcopy(region)
        trial=self.runner if runner is None else runner
        self.halt=threading.Event();self.result=None
        self.progress=queue.Queue(maxsize=1);self.finished=queue.Queue(maxsize=1)
        def work():
            try:result=trial(api,target,region,self.halt,self.publish)
            except Exception:result=dict(counts={},source={},error='capture_failed',cancelled=self.halt.is_set())
            self.finished.put_nowait(result)
        self.thread=self.thread_factory(target=work,name='WindowCaptureTest',daemon=True)
        try:self.thread.start()
        except Exception:self.thread=None;raise

    def cancel(self):self.halt.set()

    def poll(self):
        progress=None
        try:progress=self.progress.get_nowait()
        except queue.Empty:pass
        if self.thread is not None and not self.thread.is_alive():
            try:self.result=self.finished.get_nowait()
            except queue.Empty:self.result=dict(counts={},source={},error='worker_ended',cancelled=False)
            self.thread=None
            # A failed native stop must not permit another native test.
            if self.result.get('error')=='stop_failed':self.failed_stop=True
        return progress,self.result

