"""Native blue consumable candidates; only observed D-grade is authorized.

Generic blue lines and strict colour-profile verification are comparison-only.
Do not infer a grade, quantity, or consumable from an unknown shape.
"""
import re
import hashlib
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


# Verified full-line foreground pair, 0.63.28 final evidence row 01.
# Both thresholds, nine ink rows and exact width are required. No OCR
# letter substitution and no generic grade expansion.
_D_GRADE_06328_PAIR=(
    'aad6770275cddf27c30d6183f752a82abef12a616905a47b527beaa1a49c2654',
    '0de250bab7da2b48bd1cd3be30039e99eb87d977f3daa6733520d6b5677168a6',
)

# 0.63.30 row 07, verified visually as D-grade.
_D_GRADE_06330_PAIR=(
    '782041646a1fa82e46434a96d40c70a2f55c6ebcc85c99c7e1036da0cdd64da1',
    'cf87c024be1abdcc99a90edf929bfd39141ea9dbf09673d1faf3e8b9858ee205',
)

def _verified_d_grade_pair(low,high,lo,hi):
    if lo!=hi or len(lo)!=3:return False
    left,right=lo[0][0],lo[-1][1]
    pair=(low[:,left:right],high[:,left:right])
    return all(m.shape==(9,129) for m in pair) and tuple(
        hashlib.sha256(np.packbits(m).tobytes()).hexdigest() for m in pair
    ) in (_D_GRADE_06328_PAIR,_D_GRADE_06330_PAIR)


def candidate_details(row):
    """Return raw, canonical, strict-paired and ink-height evidence, or None."""
    layout=_blue_layout(row)
    if layout is None:return None
    low,high,lo,hi=layout
    a=[decode_word(low[:,x:y]) for x,y in lo]
    b=[decode_word(high[:,x:y]) for x,y in hi]
    if a!=b or any(word is None for word in a):
        if _verified_d_grade_pair(low,high,lo,hi):
            return 'Use Soulshot: D-Grade.','Use Soulshot: D Grade.',False,9
        return None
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
