"""Bounded exact observed-word cache for detached immutable research indexes."""
from functools import lru_cache
from types import MappingProxyType
import numpy as np
from paired_glyphs import decode_observed_masks,unpack_word_pair,THRESHOLDS


class _Identity:
    """Retain the actual index object; object IDs cannot alias after eviction."""
    __slots__=('value',)
    def __init__(self,value):self.value=value
    def __hash__(self):return id(self.value)
    def __eq__(self,other):return isinstance(other,_Identity) and self.value is other.value


def _read(low,high,profile,gap,thresholds,weak,indexes):
    a,b,pairs=indexes
    def lookup(p,t,h):return a if t==thresholds[0] else b if t==thresholds[1] else {}
    return decode_observed_masks(low,high,profile,gap,lookup,pairs,
                                thresholds=thresholds,weak_edges=weak)


@lru_cache(maxsize=512)
def _packed(profile,gap,thresholds,weak,h,w,lo,hi,a,b,pairs):
    low,high=unpack_word_pair(h,w,lo,hi)
    return _read(low,high,profile,gap,thresholds,weak,(a.value,b.value,pairs.value))


def read(low,high,profile,gap,indexes,*,thresholds=None,weak_edges=False):
    """Only fixed detached indexes from the corpus builders may be cached.

    Mutable research overlays bypass caching. Input geometry is already
    validated by the caller; only immutable packed bytes survive this call.
    Results contain only a string or None and a fixed reason.
    """
    ts=THRESHOLDS[profile] if thresholds is None else thresholds
    if not all(type(i) is MappingProxyType for i in indexes):
        return _read(low,high,profile,gap,ts,weak_edges,indexes)
    h,w=low.shape
    lo=np.packbits(low).tobytes()
    hi=lo if low is high else np.packbits(high).tobytes()
    return _packed(profile,gap,ts,weak_edges,h,w,lo,hi,*(_Identity(i) for i in indexes))


def cache_summary():
    info=_packed.cache_info()
    return dict(entries=info.currsize,capacity=info.maxsize,hits=info.hits,misses=info.misses)


def clear_cache():
    _packed.cache_clear()
