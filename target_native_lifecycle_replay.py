"""SHA-bound native lifecycle replay using only retained target frame pixels.

Simulated window, desktop and clock; no Windows APIs, OCR, timers or writes.
The replay uses actual guarded capture and lifecycle logic, but is not a
measurement of live capture cost or eligibility changes between samples.
"""
import argparse,json
from target_replay import _bound_samples,_validated_labels
from target_labels import read_label_document
from target_native_lifecycle import NativeTargetLifecycle
from target_tracking import stamp,MAX_GAP_SECONDS
from target_icon_replay import replay as icon_replay,native_name
from window_focus import Target


class ReplayWindow:
    target=Target(1,2,'Replay',1200,600,'Replay')
    def title(self,hwnd):return self.target.title
    def window_class(self,hwnd):return self.target.window_class
    def usable(self,hwnd):return hwnd==self.target.hwnd
    def pid(self,hwnd):return self.target.pid
    def foreground(self):return self.target.hwnd
    def geometry(self,hwnd):return (0,0,self.target.width,self.target.height)
    def region_clear(self,hwnd,region):return True


def replay(path,document):
    samples,raw=_bound_samples(path,document,True)
    labels=_validated_labels(raw,samples)
    owner=NativeTargetLifecycle();owner.begin('replay')
    window=ReplayWindow();target=window.target
    desktop=dict(left=0,top=0,width=target.width,height=target.height)
    first=None;last=None;last_id=None;last_geometry=None;now=0;interruptions=0
    for meta,frame in samples:
        captured=meta['captured'];time=stamp(captured);ident=meta['id']
        geometry=(meta['width'],meta['height'],tuple(sorted(meta['name'].items())))
        if first is None:first=time
        # Simulated monotonic time is derived from the retained wall stamps.
        # Explicit breaks preserve the observed capture-order discontinuities.
        now=max(now+0.000001,(time-first).total_seconds())
        if last is not None and (ident!=last_id+1 or geometry!=last_geometry or
                time<=last or (time-last).total_seconds()>MAX_GAP_SECONDS):
            owner.interrupt(now);interruptions+=1
        last,last_id,last_geometry=time,ident,geometry
        if str(ident) not in labels:
            owner.interrupt(now);continue
        calibration=dict(schema=1,enabled=True,title=target.title,window_class=target.window_class,
            width=target.width,height=target.height,frame=dict(left=0,top=0,width=meta['width'],height=meta['height']),
            name=meta['name'])
        owner.sample(window,target,calibration,desktop,lambda rect:frame,
                     lambda:'eligible',lambda:now,lambda:captured)
    data=owner.finish(now)
    expected=icon_replay(path,document,name_reader=native_name)['continuity_comparison']['gated']
    spans=data['spans'] if data is not None else []
    if spans!=expected['candidate_spans']:
        raise AssertionError('Native capture lifecycle differs from gated timeline replay')
    return dict(samples=len(samples),labelled=len(labels),discontinuities=interruptions,
                diagnostics=owner.diagnostics(),tracking=data,interval_comparison=expected['interval_comparison'],
                scope='Offline simulated window and capture clock; original retained pixels. No live timing, archive writes or kill authority.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle');p.add_argument('labels')
    args=p.parse_args();print(json.dumps(replay(args.bundle,read_label_document(args.labels)),indent=2))
