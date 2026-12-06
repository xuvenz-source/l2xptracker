"""Research-only trace comparison for unequal threshold glyph boundaries.

Never used by runtime recognition. Require unique segmentation paths, not
merely equal spellings; retain individual group boundaries and labels.
"""
import numpy as np
from glyph_core import memoized_paths,next_ink_columns
from paired_glyphs import nested_word_masks,THRESHOLDS,profile_index,decode_masks_with_index


def unique_path(mask,index,max_gap=3):
    if mask.ndim!=2 or mask.shape[0] not in (9,12) or not 1<=mask.shape[1]<=128:return None
    ink=mask.any(0);w=len(ink)
    if not ink[0] or not ink[-1]:return None
    following=next_ink_columns(ink)
    widths=sorted(index)
    def paths(recurse,start):
        if start==w:return ((),)
        found=[]
        for width in widths:
            stop=start+width
            if stop>w:break
            if not ink[stop-1] or (stop<w and ink[stop]):continue
            nxt=following[stop]
            if stop<w and not 1<=nxt-stop<=max_gap:continue
            labels=index[width].get(np.packbits(mask[:,start:stop]).tobytes(),())
            for label in sorted(labels):
                for tail in recurse(recurse,nxt):
                    found.append(((start,stop,label),)+tail)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    results=memoized_paths(paths,0)
    return results[0] if len(results)==1 else None


def compare_paths(low,high,profile,lookup=profile_index):
    if profile not in THRESHOLDS:return None,'unsupported_profile'
    masks,reason=nested_word_masks(low,high)
    if masks is None:return None,reason
    low,high=masks;h,w=low.shape
    # Identical outer bounds and original nested pixels; no re-alignment.
    if not all(mask[:,0].any() and mask[:,-1].any() for mask in masks):return None,'boundary'
    t1,t2=THRESHOLDS[profile]
    one=unique_path(low,lookup(profile,t1,h));two=unique_path(high,lookup(profile,t2,h))
    if one is None or two is None:return None,'missing_or_ambiguous_path'
    if tuple(x[2] for x in one)!=tuple(x[2] for x in two):return None,'group_conflict'
    changes=[]
    for (a,b,label),(c,d,_) in zip(one,two):
        # A high-threshold group may only lose an outer column, never
        # acquire ink from its neighbour or move to a different group.
        if not a<=c<d<=b or c-a+b-d>1:return None,'boundary_shift'
        if (a,b)!=(c,d):changes.append(label)
    if len(changes)>1:return None,'multiple_boundary_shifts'
    return ''.join(x[2] for x in one),'one_column_shift' if changes else 'same_path'


def run():
    from joined_glyph_1106_replay import observations,overlay
    from yellow_stack_06346_1106_data import cases as new
    from yellow_stack_06346_data import cases as old
    from shared_item import _aligned_item_layout
    indexes,_=overlay(observations(include_earlier=True),profile_index)
    def lookup(p,t,h):
        return indexes.get((p,t,h),profile_index(p,t,h))
    rows=[]
    for source,expected,row,*_ in (*new(),*old()):
        if expected[1]!='Wooden Arrow':continue
        lo,hi,spans=_aligned_item_layout(row,'adena')
        for i,word in ((4,'Wooden'),(5,'Arrow.')):
            a,b=spans[i];low,high=lo[:,a:b],hi[:,a:b]
            strict,why=decode_masks_with_index(low,high,'adena',3,lookup)
            candidate,reason=compare_paths(low,high,'adena',lookup)
            rows.append(dict(source=str(source),expected=word,strict=strict,strict_reason=why,
                             candidate=candidate,reason=reason))
    return rows
