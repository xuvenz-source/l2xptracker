"""Common exact glyph indexing and distinct-spelling search.

Evidence profiles remain separate. This module contains no acquisition
grammar, colour thresholds, or authority to emit a tracked reward.
"""
import numpy as np


def unpack_mask(packed,height,width):
    """Expand packed foreground bits with one allocation, in row-major order.

    NumPy unpackbits produces contiguous uint8 zero/one values. A boolean
    view has the identical one-byte representation, including zero padding
    and count semantics, without copying the newly allocated array.
    """
    return np.unpackbits(np.frombuffer(packed,np.uint8),count=height*width).reshape(height,width).view(np.bool_)


def ink_bounds(mask):
    """Find the exact extent without allocating coordinates for every pixel."""
    ys=np.flatnonzero(mask.any(axis=1))
    if not len(ys):return None
    xs=np.flatnonzero(mask.any(axis=0))
    return int(ys[0]),int(ys[-1])+1,int(xs[0]),int(xs[-1])+1


def column_spans(xs,gap,*,differences=None):
    """Exact occupied-column spans without allocating an array per group."""
    if not len(xs):return []
    differences=np.diff(xs) if differences is None else differences
    breaks=np.flatnonzero(differences>gap)
    starts=[int(xs[0]),*(int(xs[i+1]) for i in breaks)]
    stops=[*(int(xs[i])+1 for i in breaks),int(xs[-1])+1]
    return list(zip(starts,stops))


def pad_packed(raw,h,w,height):
    """Extend a row-major packed foreground mask with blank baseline rows.

    Preserve the legacy normalization of unused padding bits. Callers
    requiring canonical input must validate the original bytes first.
    """
    n=h*w
    size=(n+7)//8
    if len(raw)<size:raise ValueError('Incomplete packed glyph')
    key=raw[:size]
    if n%8:key=key[:-1]+bytes((key[-1] & (255 << (8-n%8)),))
    return key.ljust((height*w+7)//8,b'\x00')


def add_variants(index,labels,height):
    """Merge height/width/hex records without replacing competing labels."""
    for label,variants in labels.items():
        for h,w,bits in variants:
            if h>height:continue
            key=pad_packed(bytes.fromhex(bits),h,w,height)
            index.setdefault(w,{}).setdefault(key,set()).add(label)


def memoized_paths(search,start):
    """Memoize a bounded segmentation search without recursive closure cycles.

    The callback receives the visitor explicitly. The memo holds only
    search results, so neither visitor nor captured word masks survive
    the call merely because a recursive cache references itself.
    """
    memo={}
    def visit(recurse,pos):
        if pos not in memo:memo[pos]=search(recurse,pos)
        return memo[pos]
    return visit(visit,start)


def next_ink_columns(ink):
    """Map each column boundary to the next occupied column or end.

    Used by exact segmentation paths to avoid repeatedly walking the
    same blank run for different glyph widths or competing paths.
    """
    end=len(ink)
    following=[end]*(end+1)
    cursor=end
    for pos in range(end-1,-1,-1):
        if ink[pos]:cursor=pos
        following[pos]=cursor
    return following


def segment_end_columns(ink,eligible=None):
    """Potential group end columns, excluding stops before occupied ink.

    The optional stronger threshold supplies eligible final columns.
    No requirement is placed on interior blank columns of joined groups.
    """
    return (ink if eligible is None else eligible) & ~np.r_[ink[1:],False]


def distinct_spellings(mask,index,*,ordered_widths=False,max_gap=3):
    """Return at most two distinct full-ink spellings.

    The legacy reader retains insertion order; the pooled reader uses
    ascending widths. Joined groups can span interior blank columns.
    Distinct spellings, not distinct paths, are the ambiguity criterion.
    The stricter profile-paired reader deliberately has its own criterion.
    """
    if type(max_gap) is not int or max_gap not in (3,4):return ()
    if mask.ndim!=2 or mask.shape[0] not in (9,12) or not 1<=mask.shape[1]<=128:
        return ()
    return segment_spellings(mask,sorted(index) if ordered_widths else tuple(index),index,
                             ordered_widths=ordered_widths,max_gap=max_gap)


def segment_spellings(mask,widths,index,*,ordered_widths,max_gap,labels_for=None):
    """Shared full-ink search for already validated word or numeric geometry.

    The caller owns signature normalization and the exact label index.
    This preserves distinct-spelling (not distinct-path) ambiguity.
    """
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return ()
    ends=segment_end_columns(ink)
    following=next_ink_columns(ink)
    def paths(recurse,start):
        if start==end:return ('',)
        found=[]
        for width in widths:
            if width<=0:continue
            stop=start+width
            if stop>end:
                if ordered_widths:break
                continue
            if not ends[stop-1]:continue
            # Impossible gaps reject every label at this width. Avoid
            # packing them; memoized suffixes are shared across labels.
            nxt=following[stop]
            if stop<end and not 1<=nxt-stop<=max_gap:continue
            labels=(index[width].get(np.packbits(mask[:,start:stop]).tobytes(),())
                    if labels_for is None else labels_for(start,stop))
            if not labels:continue
            tails=recurse(recurse,nxt)
            for label in labels:
                for tail in tails:
                    candidate=label+tail
                    if candidate in found:continue
                    found.append(candidate)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    return memoized_paths(paths,0)
