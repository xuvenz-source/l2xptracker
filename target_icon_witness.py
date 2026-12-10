"""Offline two-icon foreground presence witness for reviewed 160x45 geometry.

Required/allowed pixel envelopes derive only from the 20 visible frames
262..281 in the 0.63.56 bundle. No name, bar fill or background pixels are
used as positive evidence. A miss is unknown, never an absence claim.
"""
import numpy as np
from target_bar_audit import REGION

# Each record is (x,y,width,height,threshold,required,allowed), row-major
# packed MSB-first. The two thresholds share the same icon rectangles.
RECORDS=(
    (2,7,15,13,150,'0000000004403c01fc07e0178017f207e807e00f800e000000','0000001004403d01fc07e0178017f207e807e00f800e000000'),
    (2,7,15,13,190,'0000000000001c00f803e00380078003800600010004000000','0000000000001c00f803e00380078003800600010004000000'),
    (144,7,11,13,150,'00000000306318360380701b063183000000','00000000306318360380701b063183000000'),
    (144,7,11,13,190,'00000000306318360380000b040082000000','00000000306318360380000b040082000000'),
)
_COMPILED=tuple((x,y,w,h,t,int(req,16),int(allow,16)) for x,y,w,h,t,req,allow in RECORDS)


def icon_masks(frame):
    """Return exact gold foreground masks, independent of name and red fill."""
    if not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8 or frame.shape!=(45,160,3):
        return None
    # Absolute channel bounds deliberately retain white/gold highlights.
    # No subtraction in uint8, adaptive threshold, translation or scaling.
    out=[]
    for x,y,w,h,t,_,_ in _COMPILED:
        r,g,b=frame[y:y+h,x:x+w].transpose(2,0,1)
        out.append((r>=t)&(g>=t-25)&(b>=t-70))
    return tuple(out)


def inspect(frame,region):
    if not isinstance(region,dict) or region!=REGION:return dict(state='unknown',reason='unsupported_geometry',anchors=[])
    masks=icon_masks(frame)
    if masks is None:return dict(state='unknown',reason='unsupported_geometry',anchors=[])
    rows=[]
    for i,(mask,(_,_,w,h,t,required,allowed)) in enumerate(zip(masks,_COMPILED)):
        bits=int.from_bytes(np.packbits(mask).tobytes(),'big')
        rows.append(dict(icon='left' if i<2 else 'right',threshold=t,
                         missing=(required&~bits).bit_count(),extra=(bits&~allowed).bit_count()))
    ok=all(not r['missing'] and not r['extra'] for r in rows)
    return dict(state='target' if ok else 'unknown',reason='icon_witness' if ok else 'icon_mismatch',anchors=rows)


class TargetIconWitness:
    """Presence-side adapter for offline TargetRecognition composition only."""
    def __init__(self,region):
        self.region=dict(region) if isinstance(region,dict) else None

    def classify(self,frame):
        return inspect(frame,self.region)['state']


def training_envelopes(frames):
    """Recompute only from explicitly reviewed positive training frames.

    Used by replay to verify the fixed envelope provenance, not at runtime.
    Every input must have the reviewed geometry; no dynamic model update.
    """
    required=allowed=None;count=0
    for frame in frames:
        masks=icon_masks(frame)
        if masks is None:raise ValueError('Unsupported training geometry')
        if required is None:
            required=[m.copy() for m in masks];allowed=[m.copy() for m in masks]
        else:
            for a,b,m in zip(required,allowed,masks):a &= m;b |= m
        count+=1
    if not count:raise ValueError('Missing positive training evidence')
    return tuple((np.packbits(a).tobytes().hex(),np.packbits(b).tobytes().hex()) for a,b in zip(required,allowed))
