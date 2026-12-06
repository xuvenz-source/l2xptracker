"""Exact paired green acquisition suffixes from 0.63.33 review evidence.

No recipient pixels or name labels are retained. These witnesses can verify
the item only; they never independently authorize an acquisition.
"""
import hashlib
import re
import numpy as np
from chat_native import parts

PAIRS={
 # 0.63.38 30-minute snapshot rows 01 and 08 share this acquisition suffix.
 (9,124,'7927568540867315c047ceee807ec8f1517380a6603fb583e95c3ccfa9294796','388613111ab36c221652c84b6477271ac52071c10c6b451b6e46e20f4780c951'):'Iron Ore',
 (12,151,'ffd4236241fc3dba9cc975ae3ed6f1d897aabfdf8d104e78eb1997d8d535d852','0efd6475856d77ed01c81b0f48bcba255bb3d86e2e4b89551a775580c81c6288'):'Silver Nugget',
 (9,118,'900f9e880408462341b0959c5676ca13e82d5011936dfd064fdda133b98f709f','1a146ce02c30ff7efbbc111e967057e31191a2cacabc70cf40e47064cc5eef72'):'Varnish',
}

GEOMETRY=frozenset(key[:2] for key in PAIRS)

def recognise(row):
    details=recognise_details(row)
    return details[0] if details else None


def recognise_details(row,*,_mask_for=None):
    """Return (verified item, independently verified recipient or None).

    The recipient is compared only after the entire acquisition suffix
    matches; unknown glyphs abstain. No character-name dictionary or
    session-specific templates are added to the persistent library.
    """
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 14<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None
    r,g,b=row.transpose(2,0,1)
    bounds=None;pair=[];recipient_masks=[]
    for t in (230,250):
        mask=(g>=t)&(r<90)&(b<90) if _mask_for is None else _mask_for(t)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
        spans=parts(mask,4)
        if len(spans) not in (4,5) or any(not 4<=c-b<=9 for (_,b),(c,_) in zip(spans,spans[1:])):return None
        # Keep the first word (recipient) outside the witness entirely.
        left,right=spans[1][0],spans[-1][1]
        ys=np.flatnonzero(mask[:,left:right].any(1))
        if not len(ys):return None
        top,bottom=int(ys[0]),int(ys[-1])+1
        current=(top,bottom,left,right,tuple(spans))
        if bounds is not None and bounds!=current:return None
        bounds=current
        h,w=bottom-top,right-left
        if (h,w) not in GEOMETRY:return None
        pair.append(hashlib.sha256(np.packbits(mask[top:bottom,left:right]).tobytes()).hexdigest())
        # Use the common line baseline, not a separately shifted first word.
        ys_all=np.flatnonzero(mask.any(1));a,b=spans[0]
        recipient_masks.append((int(ys_all[0]),int(ys_all[-1])+1,mask[ys_all[0]:ys_all[-1]+1,a:b]))
    item=PAIRS.get((h,w,*pair))
    if item is None:return None
    recipient=None
    (y1,z1,low),(y2,z2,high)=recipient_masks
    if (y1,z1)==(y2,z2) and low.shape==high.shape:
        from paired_glyphs import paired_word
        candidate=paired_word(low,high,'item')
        if candidate and re.fullmatch(r'[A-Za-z][A-Za-z0-9-]{0,31}',candidate) and candidate.casefold()!='you':
            recipient=candidate
    return item,recipient
