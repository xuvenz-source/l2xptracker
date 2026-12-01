"""Stricter native glyph verification, deliberately comparison-only.

Unlike the pooled reader, every matched character/group must have exact
evidence in the observed colour and threshold and share its boundaries
across both masks. Reject multiple segmentation paths even if their
spellings are identical. No inferred pixels, tolerances or text aliases.
"""
from functools import lru_cache

import numpy as np

from chat_glyphs import inventory

THRESHOLDS={'item': (230,250), 'adena': (180,195), 'consumable': (230,250)}


@lru_cache(maxsize=12)
def profile_index(profile,threshold,height):
    index={}
    for label,variants in inventory().get(profile,{}).get(str(threshold),{}).items():
        for h,w,bits in variants:
            if h>height:continue
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),
                               count=h*w).reshape(h,w)
            if h<height:mask=np.pad(mask,((0,height-h),(0,0)))
            index.setdefault(w,{}).setdefault(np.packbits(mask).tobytes(),set()).add(label)
    return index


def paired_word(low,high,profile):
    """One exact common segmentation, or None. Both masks are consumed."""
    return paired_word_details(low,high,profile)[0]


def paired_word_details(low,high,profile):
    """Return (word or None, fixed reason), with no extra segmentation.

    Reasons describe verification conditions, not the identity of a glyph
    or the correctness of a candidate. Never export pixel masks or text.
    """
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if profile not in THRESHOLDS:
        return None,'unsupported_profile'
    if low.ndim!=2 or low.shape!=high.shape:
        return None,'geometry'
    h,w=low.shape
    if h not in (9,12) or not 1<=w<=128:
        return None,'geometry'
    if np.any(high & ~low):
        return None,'non_nested'
    return _paired_packed(profile,h,w,np.packbits(low).tobytes(),np.packbits(high).tobytes())


@lru_cache(maxsize=2048)
def _paired_packed(profile,h,w,low_bits,high_bits):
    # Cache exact bounded word masks, not RGB screenshots or item events.
    # Both thresholds, dimensions and colour profile are part of the key.
    low=np.unpackbits(np.frombuffer(low_bits,np.uint8),count=h*w).reshape(h,w).astype(bool)
    high=np.unpackbits(np.frombuffer(high_bits,np.uint8),count=h*w).reshape(h,w).astype(bool)
    ink=low.any(0);strong=high.any(0)
    if not (ink[0] and ink[-1] and strong[0] and strong[-1]):return None,'boundary'
    t1,t2=THRESHOLDS[profile]
    a=profile_index(profile,t1,h);b=profile_index(profile,t2,h)
    widths=sorted(a.keys() & b.keys())
    @lru_cache(maxsize=None)
    def paths(start):
        if start==w:return ((),)
        found=[]
        for width in widths:
            stop=start+width
            if stop>w:
                break
            if not strong[start] or not strong[stop-1] or (stop<w and ink[stop]):
                continue
            one=a[width].get(np.packbits(low[:,start:stop]).tobytes())
            if not one:continue
            two=b[width].get(np.packbits(high[:,start:stop]).tobytes())
            if not two:continue
            common=one & two
            if not common:continue
            # A viable ambiguous alternative must invalidate a competing
            # clean segmentation too, not disappear from the search.
            ambiguous=len(one)!=1 or one!=two
            nxt=stop
            while nxt<w and not ink[nxt]:nxt+=1
            if stop<w and not 1<=nxt-stop<=3:continue
            label=min(common)
            for tail in paths(nxt):
                path=((start,stop,label),)+tail
                if ambiguous:return (path,path)
                found.append(path)
                if len(found)>1:return tuple(found)
        return tuple(found)
    result=paths(0)
    if not result:return None,'no_common_segmentation'
    if len(result)!=1:return None,'ambiguous_segmentation'
    return ''.join(label for _,_,label in result[0]),'verified'
