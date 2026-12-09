"""Offline geometry audit of calibrated reward foregrounds.

Measure ink at candidate cuts and outside complete physical slots. This is
not an alignment selector: a cut-free lattice may still be wrong, and
foreground pixels alone do not identify rewards or prove clipping.
"""
import numpy as np
from chat_style import row_bounds
from chat_native import reward_mask_reader,green_mask_reader

PROFILES=(('xp',(235,245)),('adena',(180,195)),('item',(230,250)),('shot',(230,250)))

def foreground_profiles(rgb):
    if (not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8 or rgb.ndim!=3
            or rgb.shape[2]!=3 or min(rgb.shape[:2])<1 or rgb.shape[0]*rgb.shape[1]>1000000):
        raise ValueError('Unsupported chat context geometry')
    result=[]
    for kind,thresholds in PROFILES:
        reader=green_mask_reader(rgb) if kind=='item' else reward_mask_reader(rgb,kind)
        for threshold in thresholds:
            mask=reader(threshold)
            counts=mask.sum(axis=1)
            crossing=(mask[:-1]&mask[1:]).sum(axis=1)
            result.append((kind,threshold,[(int(i),int(counts[i])) for i in np.flatnonzero(counts)],
                           [(int(i)+1,int(crossing[i])) for i in np.flatnonzero(crossing)]))
    return result

def boundary_report(height,width,profiles,pitch,phase):
    if (type(height) is not int or type(width) is not int or min(height,width)<1
            or height*width>1000000 or type(pitch) is not int or not 10<=pitch<=40
            or type(phase) is not int or not 0<=phase<pitch):
        raise ValueError('Unsupported lattice geometry')
    start,end=row_bounds(height,pitch,phase)
    cuts=[y for y in range(start+pitch,end,pitch) if 0<y<height]
    result=[]
    for kind,threshold,occupied,crossings in profiles:
        ink=dict(occupied);cross=dict(crossings)
        # Boundary at y lies between original rows y-1 and y.
        contacts=[dict(row=y,above=ink.get(y-1,0),below=ink.get(y,0),connected=cross.get(y,0))
                  for y in cuts if ink.get(y-1,0) or ink.get(y,0)]
        result.append(dict(profile=kind,threshold=threshold,contacts=contacts,
            connected_pixels=sum(c['connected'] for c in contacts),
            excluded_top_ink=sum(n for y,n in ink.items() if y<start),
            excluded_bottom_ink=sum(n for y,n in ink.items() if y>=end),
            last_complete_row_ink=ink.get(end-1,0) if end>start else 0))
    return dict(pitch=pitch,phase=phase,start=start,end=end,internal_cuts=cuts,profiles=result)

def compare_lattices(rgb,lattices):
    """Use the same source pixels for every explicitly supplied lattice."""
    profiles=foreground_profiles(rgb)
    return [boundary_report(*rgb.shape[:2],profiles,p,phase) for p,phase in lattices]
