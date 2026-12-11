"""Offline comparison of complete rewards using same-colour paired glyphs.

Geometry and exact token helpers can be reused by a separately gated reader.
This module alone grants no reward authority. No fuzzy matching, generated
glyphs, or full-line witnesses are consulted.
"""
import re
import numpy as np
from chat_native import colour_mask,column_spans
from paired_glyphs import THRESHOLDS,paired_word_details

PATTERNS={
    'xp':re.compile(r'You have acquired ([1-9][0-9]{0,6}) XP and (0|[1-9][0-9]{0,6}) SP\.'),
    'adena':re.compile(r'You have (?:earned|obtained) ([1-9][0-9]{0,6}) Adena\.'),
}

def word_layouts(mask,kind):
    """Only the observed Small-chat 4/5-blank boundary conventions.

    XP uses five or more blank columns; Adena has both conventions.
    Keep the full geometry and never choose a layout using OCR or grammar.
    """
    count=8 if kind=='xp' else 5
    layouts=[]
    xs=np.flatnonzero(mask.any(0));differences=np.diff(xs)
    for gap in ((5,) if kind=='xp' else (4,5)):
        spans=column_spans(xs,gap,differences=differences)
        if len(spans)!=count:continue
        if not all(gap<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):continue
        if spans not in layouts:layouts.append(spans)
    return layouts


def _reward_bodies(row,kind,*,_mask_for=None):
    """Common colour, baseline and intact-row gates, before word segmentation."""
    if kind not in PATTERNS:return None,'unsupported_profile'
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None,'geometry'
    bodies=[]
    for threshold in THRESHOLDS[kind]:
        mask=colour_mask(row,kind,threshold) if _mask_for is None else _mask_for(threshold)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return None,'edge_pixels'
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):
            return None,'glyph_height'
        bodies.append((int(ys[0]),mask[ys[0]:ys[-1]+1]))
    (y1,low),(y2,high)=bodies
    if y1!=y2 or low.shape!=high.shape or np.any(high & ~low):
        return None,'threshold_geometry'
    return (low,high),'bodies_verified'


def _reward_geometry(row,kind,*,_mask_for=None):
    """Return shared masks and one common layout, or a fixed rejection reason."""
    bodies,reason=_reward_bodies(row,kind,_mask_for=_mask_for)
    if bodies is None:return None,reason
    low,high=bodies
    layouts=[word_layouts(mask,kind) for mask in bodies]
    if not all(layouts):return None,'word_layout'
    if any(len(v)!=1 for v in layouts):return None,'ambiguous_word_layout'
    spans=layouts[0][0]
    if spans!=layouts[1][0]:return None,'word_bounds'
    return (low,high,spans),'layout_verified'


def reward_geometry_reader(row,kind,*,_mask_for=None):
    """Share exact geometry or ordinary abstention between shadow readers.

    Neither decoding policy nor generated training index is shared.
    Exceptions are not cached; the second diagnostic can retry.
    """
    ready=False
    value=None
    def read():
        nonlocal ready,value
        if not ready:
            value=_reward_geometry(row,kind) if _mask_for is None else _reward_geometry(row,kind,_mask_for=_mask_for)
            ready=True
        return value
    return read


def _numeric_position(kind,i):
    return i in ((3,6) if kind=='xp' else (3,))


def candidate_details(row,kind,*,_geometry_for=None):
    """Return (numeric tuple or None, fixed reason), never a game event."""
    geometry,reason=_reward_geometry(row,kind) if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry
    words=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position(kind,i)
        word,reason=paired_word_details(low[:,a:b],high[:,a:b],kind,max_gap=4 if numeric else 3)
        if word is None:
            return None,('number' if numeric else 'context')+'_'+reason
        words.append(word)
    match=PATTERNS[kind].fullmatch(' '.join(words))
    if match is None:return None,'grammar'
    return tuple(map(int,match.groups())),'candidate'

def candidate(row,kind):
    return candidate_details(row,kind)[0]

def audit_reward_tokens(row,kind,*,_geometry_for=None):
    """Offline-only: inspect every token after the exact common layout gate.

    Unlike candidate_details, do not stop at the first unreadable token.
    A failed row geometry yields no token results. Tokens are untrusted
    comparisons; never join them to authorize rewards or learn glyphs.
    """
    geometry,reason=_reward_geometry(row,kind) if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry
    return tuple(paired_word_details(low[:,a:b],high[:,a:b],kind,
                 max_gap=4 if _numeric_position(kind,i) else 3)
                 for i,(a,b) in enumerate(spans)),reason


def word_boundary_audit(row,kind,*,_mask_for=None):
    """Describe threshold boundary disagreement without realigning words.

    Only report signed offsets for uniquely laid out corresponding words.
    No decoded text or candidate amount is emitted. Geometry remains
    subject to the original strict gate regardless of these offsets.
    """
    bodies,reason=_reward_bodies(row,kind,_mask_for=_mask_for)
    if bodies is None:return dict(status=reason,positions=[])
    layouts=[word_layouts(mask,kind) for mask in bodies]
    if not all(layouts):return dict(status='word_layout',positions=[])
    if any(len(v)!=1 for v in layouts):return dict(status='ambiguous_word_layout',positions=[])
    lo,hi=(v[0] for v in layouts)
    positions=[dict(position=i,role='number' if _numeric_position(kind,i) else 'context',
                    start_delta=c-a,stop_delta=d-b,
                    overlap=max(0,min(b,d)-max(a,c)))
               for i,((a,b),(c,d)) in enumerate(zip(lo,hi))]
    return dict(status='layout_verified' if lo==hi else 'word_bounds',positions=positions)
