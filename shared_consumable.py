"""Native blue consumable candidates; only observed D-grade is authorized.

Generic blue lines and strict colour-profile verification are comparison-only.
Do not infer a grade, quantity, or consumable from an unknown shape.
"""
import re
import numpy as np
from chat_native import colour_mask, parts
from chat_glyphs import decode_word
from consumable_costs import canonical_shot_name


def _blue_layout(row):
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
        if not len(ys) or int(ys[-1]-ys[0])+1 not in (9,12):
            return None
        body=mask[ys[0]:ys[-1]+1]
        spans=parts(body,4)
        if not 2<=len(spans)<=8 or any(not 4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
            return None
        layouts.append((int(ys[0]),body,spans))
    (y1,low,lo),(y2,high,hi)=layouts
    if y1!=y2 or low.shape!=high.shape or len(lo)!=len(hi) or np.any(high & ~low):
        return None
    if any(abs(a-c)>1 or abs(b-d)>1 for (a,b),(c,d) in zip(lo,hi)):
        return None
    return low,high,lo,hi


def canonical_candidate(line):
    """Restrict the comparison grammar; no guessed grades or amounts."""
    match=re.fullmatch(r'Use ([A-Za-z][A-Za-z :\-]{0,79})\.',line)
    if not match:return None
    name=match[1]
    shot=canonical_shot_name(name)
    if shot is not None:return 'Use '+shot+'.'
    # Shot-like messages must pass the established exact grade parser.
    if re.search(r'(?:soulshot|spiritshot|grade)',name,re.I):return None
    if not re.fullmatch(r'[A-Za-z]+(?: [A-Za-z]+){0,5}',name):return None
    return line


def candidate_details(row):
    """Return raw, canonical, strict-paired and ink-height evidence, or None."""
    layout=_blue_layout(row)
    if layout is None:return None
    low,high,lo,hi=layout
    a=[decode_word(low[:,x:y]) for x,y in lo]
    b=[decode_word(high[:,x:y]) for x,y in hi]
    if a!=b or any(word is None for word in a):return None
    raw=' '.join(a)
    canonical=canonical_candidate(raw)
    if canonical is None:return None
    strict=False
    if lo==hi:
        # Strict comparison cannot block the existing D-grade fast path
        # if an optional diagnostic verifier fails.
        try:
            from paired_glyphs import paired_word
            strict=all(paired_word(low[:,x:y],high[:,x:y],'consumable')==word
                       for (x,y),word in zip(lo,a))
        except Exception:
            strict=None
    return raw,canonical,strict,low.shape[0]


def recognise_d_grade(row):
    details=candidate_details(row)
    if details is not None and details[0]=='Use Soulshot: D-Grade.' and details[3]==9:
        return details[1]
    return None
