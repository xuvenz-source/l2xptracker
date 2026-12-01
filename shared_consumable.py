"""Exact native D-grade Soulshot activation, verified from five C1 rows.

Only the observed full blue message at both thresholds is authorized.
No fuzzy grade substitution, generic consumable guesses, or count inference.
"""
import numpy as np
from chat_native import colour_mask, parts
from chat_glyphs import decode_word


def recognise_d_grade(row):
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3:
        return None
    if not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None
    layouts=[]
    for threshold in (230,250):
        mask=colour_mask(row,'shot',threshold)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return None
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=9:
            return None
        body=mask[ys[0]:ys[-1]+1]
        spans=parts(body,4)
        if len(spans)!=3 or any(not 4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
            return None
        if [decode_word(body[:,a:b]) for a,b in spans]!=['Use','Soulshot:','D-Grade.']:
            return None
        layouts.append((int(ys[0]),spans))
    (y1,lo),(y2,hi)=layouts
    if y1!=y2 or any(abs(a-c)>1 or abs(b-d)>1 for (a,b),(c,d) in zip(lo,hi)):
        return None
    # Canonical parser spelling also works independently of PR #36.
    return 'Use Soulshot: D Grade.'
