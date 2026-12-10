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


def _blue_layout(row,*,_mask_for=None):
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3:
        return None
    if not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None
    layouts=[]
    for threshold in (230,250):
        mask=colour_mask(row,'shot',threshold) if _mask_for is None else _mask_for(threshold)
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

# 0.63.37 final snapshot, rows 01, 08 and 09: visually confirmed D-Grade.
_D_GRADE_06337_PAIRS=(
    ('0f00c723bdc264b49da3327ae440ed46e6ceeb16fae541e14dc62e2624a7b1d4',
     '43010d2f97a8c66219e6718a48370b8822bcb92d4cead4ae6e1ac93773967561'),
    ('32399b1b693fdc956288f78fc5958f82602aa265a4f95207a7fdc934e39ed95f',
     '1fba8679e044f1bf9232612574772d32d691978a1c9d8bd7b845a1014d902f5e'),
    ('979fdd1db9b6dbfe4baece147e11570a86fe27397ba1927eda937290bc64c933',
     '0ce22f59a11ed3ae57d57b16ae2777da585f15082e555bc9daf17efacc6a9781'),
)

# 0.63.59 diagnostic fa31879c1944 rows 01 and 06: visually verified
# D-Grade, with OCR O/0 ambiguity. Both exact blue foreground masks
# have the original three word bounds and 9x129 dimensions.
_D_GRADE_06359_PAIRS=(
    ('852a5f7e98388b78e814815ac8486d1edbd2fa56f3d4555f28c69f6817998382',
     '0dd2acf806f031cdd992c063963d6878233e78c8e1c5b39289d3dc29803b3056'),
    ('b628740830c8606b494681e502ea10ec9da2d895140ce6bf050ccd00763e3c08',
     '8a3fb3f576db07c5be3a6d78809a65f986e79c3adaf008c6db52d3870876f4fb'),
)


# 0.63.60 bundle ebcb67b80bd4 row-01: raw text visually confirms
# D-Grade despite conflicting C/O/0 OCR. Exact dual-threshold witness only.
_D_GRADE_06360_PAIR=(
    '6c758e1a591d51c039af8ddaa67cff7e689b72c0b705ababe2ef5c93c2d3aae6',
    '4e5b35ef40c7fa981d0868b5fbee072edac4d32709bf7a77a0ce0fc72d215c40',
)


def _verified_d_grade_pair(low,high,lo,hi,*,pairs=None):
    if lo!=hi or len(lo)!=3:return False
    left,right=lo[0][0],lo[-1][1]
    pair=(low[:,left:right],high[:,left:right])
    if pairs is None:pairs=(_D_GRADE_06328_PAIR,_D_GRADE_06330_PAIR,*_D_GRADE_06337_PAIRS,*_D_GRADE_06359_PAIRS,_D_GRADE_06360_PAIR)
    return all(m.shape==(9,129) for m in pair) and tuple(
        hashlib.sha256(np.packbits(m).tobytes()).hexdigest() for m in pair
    ) in pairs


def candidate_details(row,*,_mask_for=None,_layout_for=None):
    """Return raw, canonical, strict-paired and ink-height evidence, or None."""
    layout=(_blue_layout(row) if _mask_for is None else _blue_layout(row,_mask_for=_mask_for)) if _layout_for is None else _layout_for()
    if layout is None:return None
    low,high,lo,hi=layout
    # Exact witnessed foreground pairs from 0.63.59 are independently
    # authorized, even when pooled word decoding cannot resolve a grade.
    if _verified_d_grade_pair(low,high,lo,hi,pairs=(*_D_GRADE_06359_PAIRS,_D_GRADE_06360_PAIR)):
        return 'Use Soulshot: D-Grade.','Use Soulshot: D Grade.',False,9
    a=[decode_word(low[:,x:y]) for x,y in lo]
    b=[decode_word(high[:,x:y]) for x,y in hi]
    # Preserve strict word diagnostics for successful pooled D-grade
    # decoding. A verified full pair can also resolve a conflicting word.
    if a!=b or any(word is None for word in a) or ' '.join(a)!='Use Soulshot: D-Grade.':
        if _verified_d_grade_pair(low,high,lo,hi):
            return 'Use Soulshot: D-Grade.','Use Soulshot: D Grade.',False,9
    if a!=b or any(word is None for word in a):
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


def strict_shot_token_audit(row,*,_layout_for=None):
    """Comparison-only individual blue tokens, even if pooled reading fails.

    Never align mismatched word bounds, infer grade letters, or pass a
    candidate through a full-line witness. Keep all paired abstentions.
    """
    from paired_glyphs import paired_word_details
    layout=_blue_layout(row) if _layout_for is None else _layout_for()
    if layout is None:return None,'layout',()
    low,high,lo,hi=layout
    if lo!=hi:return None,'word_bounds',()
    tokens=tuple(paired_word_details(low[:,a:b],high[:,a:b],'consumable') for a,b in lo)
    if any(value is None for value,_ in tokens):return None,'unresolved',tokens
    candidate=canonical_candidate(' '.join(value for value,_ in tokens))
    return candidate,'candidate' if candidate is not None else 'grammar',tokens
