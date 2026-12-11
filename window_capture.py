"""Opt-in Windows Graphics Capture prototype. Never a live reward source.

Only the explicitly bound HWND is captured. No game process access, input,
screen fallback, frame export, or recording. Native dependency is optional.
"""
from dataclasses import dataclass, field
from threading import Lock
import math
import time
import numpy as np

MAX_FRAME_PIXELS=16_777_216
MAX_REGION_PIXELS=2_000_000
MAX_REGIONS=16
MAX_AGE=.5


@dataclass(frozen=True)
class FrameGeometry:
    width:int
    height:int
    client_x:int
    client_y:int
    client_width:int
    client_height:int


def target_geometry(api,target):
    """Resolve window frame to calibrated client, using exact screen bounds."""
    h=target.hwnd
    if not api.usable(h) or api.pid(h)!=target.pid:return None
    if target.window_class and api.window_class(h)!=target.window_class:return None
    client=api.geometry(h);frame=api.capture_frame_bounds(h)
    if client is None or frame is None:return None
    x,y,w,height=client;fx,fy,fw,fh=frame
    if (w,height)!=(target.width,target.height):return None
    dx,dy=x-fx,y-fy
    if min(dx,dy)<0 or min(w,height,fw,fh)<=0 or dx+w>fw or dy+height>fh:
        return None
    if fw*fh>MAX_FRAME_PIXELS:return None
    return FrameGeometry(fw,fh,dx,dy,w,height)


def region_slices(geometry,regions):
    if not isinstance(regions,dict) or not 1<=len(regions)<=MAX_REGIONS:
        raise ValueError('Invalid capture region set')
    total=0;result={}
    for name,rect in regions.items():
        if not isinstance(name,str) or not name:raise ValueError('Invalid region name')
        if set(rect)!={'left','top','width','height'}:raise ValueError('Invalid region')
        l,t,w,h=(rect[k] for k in ('left','top','width','height'))
        if any(type(v) is not int for v in (l,t,w,h)) or min(l,t)<0 or min(w,h)<=0:
            raise ValueError('Invalid region coordinates')
        if l+w>geometry.client_width or t+h>geometry.client_height:
            raise ValueError('Region outside client')
        total+=w*h
        if total>MAX_REGION_PIXELS:raise ValueError('Capture region pixel budget exceeded')
        x=geometry.client_x+l;y=geometry.client_y+t
        result[name]=(slice(y,y+h),slice(x,x+w))
    return result


def crop_regions(bgra,geometry,regions):
    """Strict BGRA geometry, detached RGB crops; never resize or infer borders."""
    return crop_slices(bgra,geometry,region_slices(geometry,regions))


def crop_slices(bgra,geometry,slices):
    """Use prevalidated immutable coordinates for a fixed capture session."""
    if (not isinstance(bgra,np.ndarray) or bgra.dtype!=np.uint8
            or bgra.shape!=(geometry.height,geometry.width,4)):
        raise ValueError('Frame geometry or format mismatch')
    result={}
    for name,(ys,xs) in slices.items():
        crop=np.array(bgra[ys,xs,2::-1],dtype=np.uint8,order='C',copy=True)
        crop.setflags(write=False)
        result[name]=crop
    return result


@dataclass(frozen=True)
class RegionFrame:
    sequence:int
    received_at:float
    source_tick:int
    crops:dict
    generation:int=0
    unavailable:frozenset=field(default_factory=frozenset)
    region_epochs:dict=field(default_factory=dict)


class LatestRegions:
    """One detached batch, bounded retention, no stale replay after invalidation."""
    def __init__(self):
        self.lock=Lock();self.latest=None;self.sequence=0;self.last_tick=None
        self.closed=False;self.generation=0
        self.region_epochs={};self.unavailable=frozenset()
        self.counts=dict(accepted=0,rejected=0,duplicate=0,invalidated=0,
                         geometry_invalid=0,black_region=0,frame_error=0,
                         timestamp_regression=0,expired=0,receipt_gap=0,
                         partial_batches=0,optional_black_regions=0)

    def token(self):
        with self.lock:return self.generation

    def submit(self,crops,source_tick,received_at,generation,*,unavailable=frozenset()):
        with self.lock:
            if self.closed or generation!=self.generation:return False
            if (type(source_tick) is not int or source_tick<0
                    or type(received_at) not in (int,float) or not math.isfinite(received_at)):
                self.counts['rejected']+=1;self._invalidate_locked();return False
            if self.last_tick is not None and source_tick<=self.last_tick:
                if source_tick==self.last_tick:self.counts['duplicate']+=1
                else:self._invalidate_locked('timestamp_regression')
                return False
            if self.latest is not None:
                gap=received_at-self.latest.received_at
                if gap<0:
                    self._invalidate_locked('timestamp_regression');return False
                if gap>MAX_AGE:self._invalidate_locked('receipt_gap')
            unavailable=frozenset(unavailable)
            if unavailable.intersection(crops):
                self.counts['rejected']+=1;self._invalidate_locked();return False
            for name in unavailable.symmetric_difference(self.unavailable):
                self.region_epochs[name]=self.region_epochs.get(name,0)+1
            self.unavailable=unavailable
            if unavailable:
                self.counts['partial_batches']+=1
                self.counts['optional_black_regions']+=len(unavailable)
            self.sequence+=1;self.last_tick=source_tick
            self.latest=RegionFrame(self.sequence,received_at,source_tick,dict(crops),self.generation,
                                    unavailable,dict(self.region_epochs))
            self.counts['accepted']+=1
            return True

    def _invalidate_locked(self,reason=None):
        self.generation+=1;self.latest=None;self.counts['invalidated']+=1
        if reason in ('geometry_invalid','black_region','frame_error',
                      'timestamp_regression','expired','receipt_gap'):self.counts[reason]+=1

    def invalidate(self,reason=None):
        with self.lock:self._invalidate_locked(reason)

    def close(self):
        with self.lock:
            self.closed=True;self.generation+=1;self.latest=None

    def read(self,after=0,*,now=None,max_age=MAX_AGE):
        with self.lock:
            # Take the implicit read timestamp after acquiring the lock.
            # A callback may publish a newer receipt while the reader waits.
            now=time.monotonic() if now is None else now
            item=self.latest
            if self.closed or item is None:return None
            if now<item.received_at:
                # An explicitly supplied older snapshot must not destroy a
                # newer publication. It is not eligible for this read.
                return None
            if not 0<=now-item.received_at<=max_age:
                self._invalidate_locked('expired');return None
            if item.sequence<=after:return None
            return RegionFrame(item.sequence,item.received_at,item.source_tick,dict(item.crops),item.generation,
                               item.unavailable,dict(item.region_epochs))

    def report(self):
        with self.lock:return dict(self.counts,closed=self.closed)


class WindowCapture:
    """Single-use capture session. Start/stop from a controller thread only."""
    def __init__(self,api,target,regions,*,factory=None,optional_regions=()):
        self.api=api;self.target=target
        self.regions={name:dict(rect) for name,rect in regions.items()}
        self.optional_regions=frozenset(optional_regions)
        if not self.optional_regions.issubset(self.regions) or self.optional_regions==set(self.regions):
            raise ValueError('Optional regions must be a proper subset of capture regions')
        self.factory=factory;self.buffer=LatestRegions()
        self.control=None;self.capture=None;self.geometry=None;self.started=False
        self.error=None;self.slices=None

    def start(self):
        if self.started or self.buffer.closed:raise RuntimeError('Capture already used')
        self.started=True
        try:
            self.geometry=target_geometry(self.api,self.target)
            if self.geometry is None:raise RuntimeError('Bound window geometry unavailable')
            self.slices=region_slices(self.geometry,self.regions)
            factory=self.factory
            if factory is None:
                from windows_capture import WindowsCapture as factory
            # Preserve OS capture border/consent and exclude cursor. Never
            # select by title or monitor and never override capture blocking.
            self.capture=factory(window_hwnd=self.target.hwnd,cursor_capture=False)
            @self.capture.event
            def on_frame_arrived(frame,control):
                self.on_frame(frame)
                if self.buffer.closed:control.stop()
            @self.capture.event
            def on_closed():
                self.buffer.close()
            self.control=self.capture.start_free_threaded()
        except Exception:
            self.buffer.close()
            raise
        return self

    def on_frame(self,frame):
        if self.buffer.closed:return
        received=time.monotonic();generation=self.buffer.token()
        try:
            if target_geometry(self.api,self.target)!=self.geometry:
                self.buffer.invalidate('geometry_invalid');return
            crops=crop_slices(frame.frame_buffer,self.geometry,self.slices)
            if target_geometry(self.api,self.target)!=self.geometry:
                self.buffer.invalidate('geometry_invalid');return
            # Never deliver black pixels as fresh data. Only explicitly
            # optional regions may be withheld without invalidating the batch.
            black=frozenset(name for name,crop in crops.items() if not crop.any())
            if black-self.optional_regions:
                self.buffer.invalidate('black_region');return
            for name in black:del crops[name]
            self.buffer.submit(crops,frame.timespan,received,generation,unavailable=black)
        except Exception:
            self.error='frame_rejected';self.buffer.invalidate('frame_error')

    def read(self,after=0,*,now=None):
        if self.buffer.closed:return None
        if target_geometry(self.api,self.target)!=self.geometry:
            self.buffer.invalidate('geometry_invalid');return None
        try:
            if self.control is not None and self.control.is_finished():
                self.buffer.close();return None
        except Exception:
            self.error='source_status_failed';self.buffer.close();return None
        return self.buffer.read(after,now=now)

    def stop(self):
        self.buffer.close()
        control=self.control
        if control is not None:
            # Do not hold our lock across native stop/join.
            try:control.stop()
            except Exception:
                self.error='source_stop_failed'
                raise
            self.control=None
        self.capture=None

    def __enter__(self):return self.start()
    def __exit__(self,*_):self.stop()
