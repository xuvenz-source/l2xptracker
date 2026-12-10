"""Offline audit of the first reviewed 160x45 target-frame geometry.

The bar witness is descriptive foreground, not a calibrated HP percentage,
presence classifier or kill event. Unknown geometry and text overlays
remain unavailable, including red pixels without a name-like crop.
"""
import numpy as np
from target_tracking import name_crop
from target_name_geometry import name_layout

REGION=dict(left=19,top=4,width=125,height=18)

def _supported(frame,region):
    return (isinstance(frame,np.ndarray) and frame.dtype==np.uint8
            and frame.shape==(45,160,3) and region==REGION)


def inspect_bar(frame,region):
    if not _supported(frame,region):return dict(status='unsupported_geometry',rows=[])
    _,why=name_layout(name_crop(frame,region))
    return _inspect_with_layout(frame,region,why)


def _inspect_with_layout(frame,region,why):
    """Offline replay only: reuse the layout reason for this exact name crop."""
    if not _supported(frame,region):return dict(status='unsupported_geometry',rows=[])
    if why!='layout_verified':return dict(status='name_unavailable',name_geometry=why,rows=[])
    return inspect_red_geometry(frame,region)


def inspect_red_geometry(frame,region):
    """Raw geometry control, including absent/unreadable name crops.

    A red witness is not presence, health, or a kill. Do not use this
    ungated control in a live reader.
    """
    if not _supported(frame,region):return dict(status='unsupported_geometry',rows=[])
    r,g,b=frame[25:32].astype(np.int16).transpose(2,0,1)
    mask=(r>95)&(r-g>45)&(r-b>45)
    rows=[]
    for y,line in enumerate(mask,25):
        xs=np.flatnonzero(line)
        rows.append(dict(row=y,ink=int(len(xs)),
            start=int(xs[0]) if len(xs) else None,
            end=int(xs[-1])+1 if len(xs) else None,
            contiguous=bool(len(xs) and len(xs)==xs[-1]-xs[0]+1)))
    if not mask.any():return dict(status='no_red_witness',rows=rows)
    # Original 27..30 rows must all be identical, left anchored, contiguous
    # and inside the observed track. The bevel may occupy row 26 only.
    body=rows[2:6];first=body[0]
    anchored=(first['contiguous'] and first['start']==6 and first['end']<=156
              and all((row['start'],row['end'],row['contiguous'])==
                      (first['start'],first['end'],True) for row in body))
    bevel=rows[1]
    bevel_ok=(not bevel['ink'] or (anchored and bevel['contiguous'] and bevel['start']==7
                                  and bevel['end']<=first['end']))
    if not anchored or not bevel_ok or rows[0]['ink'] or rows[-1]['ink']:
        return dict(status='inconsistent_red_geometry',rows=rows)
    return dict(status='anchored_red_witness',columns=first['ink'],rows=rows)
