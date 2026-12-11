"""Developer smoke probe; no reward tracking, screenshots or game inputs."""
import argparse
from collections import Counter
import ctypes
import json
import os
import time
import numpy as np
from window_focus import Windows
from window_capture import WindowCapture


def enable_physical_coordinates():
    """Set DPI context before querying HWND geometry in this standalone process."""
    user=ctypes.WinDLL('user32',use_last_error=True)
    set_context=user.SetProcessDpiAwarenessContext
    set_context.argtypes=[ctypes.c_void_p];set_context.restype=ctypes.c_int
    if not set_context(ctypes.c_void_p(-4)):
        raise RuntimeError('Cannot establish per-monitor DPI context')


def probe(api,target,regions,seconds):
    counts=Counter();sequence=0;previous=None
    start=time.monotonic()
    with WindowCapture(api,target,regions) as source:
        while time.monotonic()-start<seconds:
            focused=api.foreground()==target.hwnd
            state='focused' if focused else 'background'
            batch=source.read(after=sequence)
            if batch is not None:
                counts[state+'_fresh_batches']+=1
                if sequence:counts['superseded_batches']+=batch.sequence-sequence-1
                sequence=batch.sequence
                pixels=batch.crops['test']
                if previous is not None and not np.array_equal(pixels,previous):
                    counts[state+'_changed_batches']+=1
                previous=pixels
            elif not api.usable(target.hwnd):counts['unavailable_polls']+=1
            else:counts[state+'_no_fresh_batch_polls']+=1
            if source.buffer.closed:break
            time.sleep(.025)
        report=source.buffer.report()
    return dict(scope='Read-only window capture smoke probe; fresh refers to callback receipt, not proven game progress. No image or text retained.',
                observations=dict(counts),source=report)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--region',nargs=4,type=int,required=True,metavar=('LEFT','TOP','WIDTH','HEIGHT'),
                   help='Client-local pixel rectangle; choose an animated game region')
    p.add_argument('--seconds',type=int,default=30)
    p.add_argument('--countdown',type=int,default=5)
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
    print(json.dumps(probe(api,target,{'test':dict(left=l,top=t,width=w,height=h)},args.seconds),indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
