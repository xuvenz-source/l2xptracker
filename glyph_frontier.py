"""Offline localization of missing exact glyph coverage, never a recognizer.

A frontier describes reachability through exact indexed groups at one
threshold. It cannot identify missing letters or authorize a spelling.
"""
import numpy as np
from glyph_core import next_ink_columns,segment_end_columns


def segmentation_frontier(mask,index,*,max_gap=3):
    """Describe exact prefix/suffix reachability without emitting labels.

    The search uses the same full-ink boundaries and gap rules as the
    independent spelling reader. A path may contain ambiguous labels:
    reachability is not unique spelling or paired verification.
    """
    if (type(max_gap) is not int or max_gap not in (3,4)
            or mask.ndim!=2 or mask.shape[0] not in (9,12)
            or not 1<=mask.shape[1]<=128):
        return dict(status='geometry')
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return dict(status='boundary')
    ends=segment_end_columns(ink)
    following=next_ink_columns(ink)
    widths=tuple(sorted(w for w in index if 0<w<=end))
    edges={}
    for start in range(end):
        if not ink[start] or (start and ink[start-1]):continue
        destinations=[]
        for width in widths:
            stop=start+width
            if stop>end:break
            if not ends[stop-1]:continue
            nxt=following[stop]
            if stop<end and not 1<=nxt-stop<=max_gap:continue
            if index[width].get(np.packbits(mask[:,start:stop]).tobytes()):
                destinations.append(nxt)
        edges[start]=destinations
    forward={0}
    for start in range(end):
        if start in forward:forward.update(edges.get(start,()))
    backward={end}
    for start in range(end-1,-1,-1):
        if any(nxt in backward for nxt in edges.get(start,())):backward.add(start)
    prefix=max(forward);suffix=min(backward)
    complete=end in forward
    return dict(status='complete_path' if complete else 'unresolved',
                width=end,reachable_prefix_boundary=prefix,
                reachable_suffix_boundary=suffix,
                unresolved_interval=[prefix,suffix] if not complete and prefix<suffix else None,
                exact_edges=sum(map(len,edges.values())),
                forward_boundaries=len(forward),backward_boundaries=len(backward))
