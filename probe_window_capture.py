"""Developer smoke probe; no reward tracking, screenshots or game inputs."""
import argparse
from collections import Counter
from contextlib import nullcontext
import ctypes
import json
import os
import time
import numpy as np
from window_focus import Windows,capture_region
from window_capture import WindowCapture
from capture_parity import ParityAudit


def enable_physical_coordinates():
    """Set DPI context before querying HWND geometry in this standalone process."""
    user=ctypes.WinDLL('user32',use_last_error=True)
    set_context=user.SetProcessDpiAwarenessContext
    set_context.argtypes=[ctypes.c_void_p];set_context.restype=ctypes.c_int
    if not set_context(ctypes.c_void_p(-4)):
        raise RuntimeError('Cannot establish per-monitor DPI context')


def visible_rect(api,target,region,desktop):
    # Even focused windows must pass the stricter occlusion check for
    # desktop parity; overlays must not pollute the comparison.
    rect,_=capture_region(api,target,region,desktop,pause_on_blur=True)
    return rect if rect is not None and api.region_clear(target.hwnd,rect) else None


def probe(api,target,regions,seconds,*,compare_visible=False):
    counts=Counter();sequence=0;previous=None;previous_context=None
    start=time.monotonic()
    audit=ParityAudit() if compare_visible else None
    pending=None;last_comparison=0.
    if compare_visible:
        import mss
        desktop=mss.mss()
    else:desktop=nullcontext()
    with desktop as screen,WindowCapture(api,target,regions) as source:
        while time.monotonic()-start<seconds:
            focused=api.foreground()==target.hwnd
            state='focused' if focused else 'background'
            batch=source.read(after=sequence)
            if batch is not None:
                counts[state+'_fresh_batches']+=1
                if sequence:counts['superseded_batches']+=batch.sequence-sequence-1
                sequence=batch.sequence
                pixels=batch.crops['test']
                # Never attribute a change across a focus/continuity boundary.
                context=(state,batch.generation)
                if previous is not None and previous_context==context and not np.array_equal(pixels,previous):
                    counts[state+'_changed_batches']+=1
                previous=pixels;previous_context=context
                if audit is not None:
                    if pending is not None:
                        before,reference,rect,began,finished=pending
                        pending=None
                        if visible_rect(api,target,regions['test'],screen.monitors[0])==rect:
                            audit.observe(before,reference,batch,'test',
                                          desktop_started=began,desktop_finished=finished)
                        else:audit.counts['visibility_changed']+=1
                    now=time.monotonic()
                    if now-last_comparison>=.5:
                        last_comparison=now
                        rect=visible_rect(api,target,regions['test'],screen.monitors[0])
                        if rect is None:audit.counts['not_visible']+=1
                        else:
                            began=time.monotonic()
                            reference=np.asarray(screen.grab(rect))[:,:,2::-1].copy()
                            finished=time.monotonic()
                            if visible_rect(api,target,regions['test'],screen.monitors[0])==rect:
                                pending=(batch,reference,rect,began,finished)
                            else:audit.counts['visibility_changed']+=1
            elif not api.usable(target.hwnd):counts['unavailable_polls']+=1
            else:counts[state+'_no_fresh_batch_polls']+=1
            if batch is None and (previous_context is not None and previous_context[0]!=state or not api.usable(target.hwnd)):
                previous=None;previous_context=None
            if pending is not None and time.monotonic()-pending[0].received_at>.25:
                audit.counts['bracket_timeout']+=1;pending=None
            if source.buffer.closed:break
            time.sleep(.025)
        report=source.buffer.report()
    if pending is not None:audit.counts['probe_ended']+=1
    return dict(parity=audit.report() if audit is not None else None,scope='Read-only window capture smoke probe; fresh refers to callback receipt, not proven game progress. No image or text retained.',
                observations=dict(counts),source=report)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--region',nargs=4,type=int,required=True,metavar=('LEFT','TOP','WIDTH','HEIGHT'),
                   help='Client-local pixel rectangle; choose an animated game region')
    p.add_argument('--seconds',type=int,default=30)
    p.add_argument('--countdown',type=int,default=5)
    p.add_argument('--compare-visible',action='store_true',help='Also compare stationary visible desktop pixels, only when game is focused and unobstructed')
    args=p.parse_args(argv)
    if os.name!='nt':p.error('Requires Windows')
    if not 5<=args.seconds<=120 or not 3<=args.countdown<=15:p.error('Duration or countdown out of range')
    l,t,w,h=args.region
    if min(l,t)<0 or min(w,h)<=0 or w*h>2_000_000:p.error('Invalid region')
    enable_physical_coordinates()
    print('Focus the intended game window now. Capture binds once at the end of the countdown.',flush=True)
    time.sleep(args.countdown)
    api=Windows();target=api.bind_foreground()
    print('Bound selected window. Keep it visible briefly, then cover it without minimising.',flush=True)
    print(json.dumps(probe(api,target,{'test':dict(left=l,top=t,width=w,height=h)},args.seconds,compare_visible=args.compare_visible),indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
