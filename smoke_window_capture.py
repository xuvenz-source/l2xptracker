"""Manual native Windows capture smoke test, never opens or binds a game.

Run only in a reviewed, isolated dependency environment on an interactive
Windows desktop. No screenshots saved, no input injection or external capture.
"""
import ctypes
from ctypes import wintypes
import json
import os
import time
import tkinter as tk
import numpy as np
from probe_window_capture import enable_physical_coordinates
from window_focus import Windows,Target
from window_capture import WindowCapture

COLOURS=('#cb3527','#289447','#346cc9')
RGB=((203,53,39),(40,148,71),(52,108,201))
REGION=dict(left=40,top=40,width=32,height=32)


def outer_handle(widget):
    user=ctypes.WinDLL('user32',use_last_error=True)
    ancestor=user.GetAncestor
    ancestor.argtypes=[wintypes.HWND,wintypes.UINT]
    ancestor.restype=wintypes.HWND
    return int(ancestor(widget.winfo_id(),2) or 0)


def sample(root,api,target,source,expected,sequence,*,covered=False,timeout=5.):
    """Require exact pixels and verify cover state during observation."""
    deadline=time.monotonic()+timeout
    wanted=np.array(expected,np.uint8)
    while time.monotonic()<deadline:
        root.update()
        batch=source.read(after=sequence)
        if batch is not None:
            sequence=batch.sequence
            geo=api.geometry(target.hwnd)
            if geo is None:return False,sequence
            rect=dict(REGION,left=geo[0]+REGION['left'],top=geo[1]+REGION['top'])
            clear=api.region_clear(target.hwnd,rect)
            if clear is not covered and (not covered or api.foreground()!=target.hwnd):
                if np.all(batch.crops['test']==wanted):return True,sequence
        if source.buffer.closed:break
        time.sleep(.025)
    return False,sequence


def run():
    if os.name!='nt':raise RuntimeError('Requires Windows')
    enable_physical_coordinates()
    root=tk.Tk()
    try:
        root.title('L2 capture test pattern');root.geometry('360x240+80+80')
        root.configure(background=COLOURS[0])
        root.update()
        api=Windows();hwnd=outer_handle(root)
        if not hwnd or api.pid(hwnd)!=os.getpid():raise RuntimeError('Test window identity mismatch')
        geo=api.geometry(hwnd)
        if geo is None:raise RuntimeError('Test window geometry unavailable')
        target=Target(hwnd,os.getpid(),'Owned capture test',geo[2],geo[3],api.window_class(hwnd))
        results={}
        with WindowCapture(api,target,{'test':REGION}) as source:
            # Change the pattern after start so change-driven capture can emit.
            root.configure(background=COLOURS[1]);root.update()
            results['visible_exact'],seq=sample(root,api,target,source,RGB[1],0)
            cover=tk.Toplevel(root);cover.title('L2 capture occlusion test')
            cover.overrideredirect(True)
            cover.geometry(f'{geo[2]}x{geo[3]}+{geo[0]}+{geo[1]}')
            cover.configure(background='#ffff00');cover.attributes('-topmost',True)
            cover.lift();cover.focus_force();root.update()
            root.configure(background=COLOURS[2]);root.update()
            results['covered_exact'],seq=sample(root,api,target,source,RGB[2],seq,covered=True)
            root.configure(background=COLOURS[0]);root.update()
            results['covered_changed_exact'],seq=sample(root,api,target,source,RGB[0],seq,covered=True)
            cover.destroy();root.update()
            root.configure(background=COLOURS[1]);root.update()
            results['restored_exact'],seq=sample(root,api,target,source,RGB[1],seq)
            results['source']=source.buffer.report()
        return dict(scope='Owned synthetic windows only; exact RGB test pattern, not Lineage 2 or reward recognition.',
                    passed=all(results[k] for k in ('visible_exact','covered_exact','covered_changed_exact','restored_exact')),
                    **results)
    finally:root.destroy()


if __name__=='__main__':
    result=run()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)
