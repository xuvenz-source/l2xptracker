"""Offline comparison of complete rewards using same-colour paired glyphs.

This module deliberately has no tracker integration or reward authority.
No fuzzy matching, generated glyphs, or full-line witnesses are consulted.
"""
import re
import numpy as np
from chat_native import colour_mask,parts
from paired_glyphs import THRESHOLDS,paired_word_details

PATTERNS={
    'xp':re.compile(r'You have acquired ([1-9][0-9]{0,6}) XP and (0|[1-9][0-9]{0,6}) SP\.'),
    'adena':re.compile(r'You have (?:earned|obtained) ([1-9][0-9]{0,6}) Adena\.'),
}

def candidate_details(row,kind):
    """Return (numeric tuple or None, fixed reason), never a game event."""
    if kind not in PATTERNS:return None,'unsupported_profile'
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None,'geometry'
    bodies=[]
    for threshold in THRESHOLDS[kind]:
        mask=colour_mask(row,kind,threshold)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return None,'edge_pixels'
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):
            return None,'glyph_height'
        bodies.append((int(ys[0]),mask[ys[0]:ys[-1]+1]))
    (y1,low),(y2,high)=bodies
    if y1!=y2 or low.shape!=high.shape or np.any(high & ~low):
        return None,'threshold_geometry'
    spans=parts(low,4)
    if spans!=parts(high,4):return None,'word_bounds'
    if len(spans)!=(8 if kind=='xp' else 5):
        return None,'word_count'
    if any(not 4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
        return None,'word_spacing'
    words=[]
    for i,(a,b) in enumerate(spans):
        word,reason=paired_word_details(low[:,a:b],high[:,a:b],kind)
        if word is None:
            role='number' if i in ((3,6) if kind=='xp' else (3,)) else 'context'
            return None,role+'_'+reason
        words.append(word)
    match=PATTERNS[kind].fullmatch(' '.join(words))
    if match is None:return None,'grammar'
    return tuple(map(int,match.groups())),'candidate'

def candidate(row,kind):
    return candidate_details(row,kind)[0]
