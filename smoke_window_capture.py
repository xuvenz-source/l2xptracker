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
REGIONS={'test':REGION,
         'vitals':dict(left=136,top=40,width=32,height=32),
         'target':dict(left=232,top=40,width=32,height=32)}


def paint(root, patches, index):
    root.configure(background=COLOURS[index])
    for offset, patch in enumerate(patches,1):
        patch.configure(background=COLOURS[(index+offset)%len(COLOURS)])
    root.update()


def outer_handle(widget):
    user=ctypes.WinDLL('user32',use_last_error=True)
    ancestor=user.GetAncestor
    ancestor.argtypes=[wintypes.HWND,wintypes.UINT]
    ancestor.restype=wintypes.HWND
    return int(ancestor(widget.winfo_id(),2) or 0)


def sample(root,api,target,source,expected,sequence,*,covered=False,timeout=5.):
    """Require exact pixels and verify cover state during observation."""
    deadline=time.monotonic()+timeout
    index=RGB.index(expected)
    wanted={name:np.array(RGB[(index+i)%len(RGB)],np.uint8)
            for i,name in enumerate(REGIONS)}
    while time.monotonic()<deadline:
        root.update()
        batch=source.read(after=sequence)
        if batch is not None:
            sequence=batch.sequence
            geo=api.geometry(target.hwnd)
            if geo is None:return False,sequence
            clear=[api.region_clear(target.hwnd,dict(r,left=geo[0]+r['left'],top=geo[1]+r['top']))
                   for r in REGIONS.values()]
            if all(value is not covered for value in clear) and (not covered or api.foreground()!=target.hwnd):
                if all(np.all(batch.crops[name]==rgb) for name,rgb in wanted.items()):
                    return True,sequence
        if source.buffer.closed:break
        time.sleep(.025)
    return False,sequence


def run():
    if os.name!='nt':raise RuntimeError('Requires Windows')
    enable_physical_coordinates()
    root=tk.Tk()
    try:
        root.title('L2 capture test pattern');root.geometry('360x240+80+80')
        patches=[tk.Frame(root,borderwidth=0,highlightthickness=0) for _ in range(2)]
        for patch,region in zip(patches,tuple(REGIONS.values())[1:]):
            patch.place(x=region['left']-8,y=region['top']-8,width=48,height=48)
        paint(root,patches,0)
        api=Windows();hwnd=outer_handle(root)
        if not hwnd or api.pid(hwnd)!=os.getpid():raise RuntimeError('Test window identity mismatch')
        geo=api.geometry(hwnd)
        if geo is None:raise RuntimeError('Test window geometry unavailable')
        target=Target(hwnd,os.getpid(),'Owned capture test',geo[2],geo[3],api.window_class(hwnd))
        results={}
        with WindowCapture(api,target,REGIONS) as source:
            # Change the pattern after start so change-driven capture can emit.
            paint(root,patches,1)
            results['visible_exact'],seq=sample(root,api,target,source,RGB[1],0)
            cover=tk.Toplevel(root);cover.title('L2 capture occlusion test')
            cover.overrideredirect(True)
            cover.geometry(f'{geo[2]}x{geo[3]}+{geo[0]}+{geo[1]}')
            cover.configure(background='#ffff00');cover.attributes('-topmost',True)
            cover.lift();cover.focus_force();root.update()
            paint(root,patches,2)
            results['covered_exact'],seq=sample(root,api,target,source,RGB[2],seq,covered=True)
            paint(root,patches,0)
            results['covered_changed_exact'],seq=sample(root,api,target,source,RGB[0],seq,covered=True)
            cover.destroy();root.update()
            paint(root,patches,1)
            results['restored_exact'],seq=sample(root,api,target,source,RGB[1],seq)
            results['source']=source.buffer.report()
        return dict(scope='Owned synthetic windows only; three exact RGB regions per batch, not Lineage 2 or reward recognition.',
                    passed=all(results[k] for k in ('visible_exact','covered_exact','covered_changed_exact','restored_exact')),
                    **results)
    finally:root.destroy()


if __name__=='__main__':
    result=run()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)
