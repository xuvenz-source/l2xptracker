"""Stricter native glyph verification, deliberately comparison-only.

Unlike the pooled reader, every matched character/group must have exact
evidence in the observed colour and threshold and share its boundaries
across both masks. Reject multiple segmentation paths even if their
spellings are identical. No inferred pixels, tolerances or text aliases.
"""
from functools import lru_cache

import numpy as np

from chat_glyphs import inventory
from glyph_core import add_variants

THRESHOLDS={'item': (230,250), 'adena': (180,195), 'consumable': (230,250)}


@lru_cache(maxsize=12)
def profile_index(profile,threshold,height):
    index={}
    add_variants(index,inventory().get(profile,{}).get(str(threshold),{}),height)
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


def partial_word_prefix(low,high,profile):
    """Exact anchored character groups before an unreadable word portion.

    Comparison-only evidence. Do not skip unknown ink, choose among
    competing group widths, or reinterpret a complete word as partial.
    At least two ASCII letters and remaining unreadable ink are required.
    """
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if profile not in THRESHOLDS or low.ndim!=2 or low.shape!=high.shape:
        return None
    h,w=low.shape
    if h not in (9,12) or not 1<=w<=128 or np.any(high & ~low):
        return None
    ink=low.any(0);strong=high.any(0)
    if not (ink[0] and ink[-1] and strong[0] and strong[-1]):
        return None
    t1,t2=THRESHOLDS[profile]
    a=profile_index(profile,t1,h);b=profile_index(profile,t2,h)
    widths=sorted(a.keys() & b.keys())
    start=0;prefix=''
    while start<w:
        options=[]
        for width in widths:
            stop=start+width
            if stop>w:break
            if not strong[start] or not strong[stop-1] or (stop<w and ink[stop]):
                continue
            one=a[width].get(np.packbits(low[:,start:stop]).tobytes(),set())
            two=b[width].get(np.packbits(high[:,start:stop]).tobytes(),set())
            if not one or not two or not one & two:continue
            nxt=stop
            while nxt<w and not ink[nxt]:nxt+=1
            if stop<w and not 1<=nxt-stop<=3:continue
            # Do not hide an ambiguous option behind a known short group.
            if len(one)!=1 or one!=two:return None
            options.append((nxt,next(iter(one))))
        if len(options)>1:return None
        if not options:break
        nxt,label=options[0]
        if not label.isascii() or not label.isalpha():return None
        prefix+=label
        start=nxt
    return prefix if start<w and len(prefix)>=2 else None
