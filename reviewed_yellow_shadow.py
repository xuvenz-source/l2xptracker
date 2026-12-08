"""Evidence-gated comparison of four manually reviewed 0.63.54 digit masks.

Not a credit reader. No training modules, raw captures or runtime learning.
Each shape has one training row and no leave-one-row-out recovery. Keep
the additions out of the ordinary and pooled indexes until independent
new gameplay supports them.
"""
from functools import lru_cache
from types import MappingProxyType
from paired_glyphs import profile_index,decode_masks_with_index,paired_word_details
from paired_reward_glyphs import _reward_geometry,PATTERNS,_numeric_position

# Exact nine-row, threshold 180 masks, confirmed by CI 48121449838.
# (label, width, packed hex, original 1716 evidence row)
DIGITS=(('0',5,'74a318c63370',6),('8',5,'74e3b74e3370',3),
        ('0',5,'76e318c63b70',4),('9',6,'7b286185f04270',1))

@lru_cache(maxsize=1)
def numeric_index():
    original=profile_index('adena',180,9)
    index={w:{bits:frozenset(labels) for bits,labels in bucket.items()} for w,bucket in original.items()}
    for label,w,bits,_ in DIGITS:
        key=bytes.fromhex(bits)
        bucket=index.setdefault(w,{})
        # A later baseline corpus change must never overwrite a conflict.
        if key not in bucket:bucket[key]=frozenset((label,))
    return MappingProxyType({w:MappingProxyType(bucket) for w,bucket in index.items()})

def _lookup(profile,t,h):
    if (profile,t,h)==('adena',180,9):return numeric_index()
    return profile_index(profile,t,h)

def numeric_candidate(row,*,_geometry_for=None):
    """Exact paired reward grammar with experimental numeric-slot shapes."""
    geometry,reason=_reward_geometry(row,'adena') if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry
    words=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position('adena',i)
        if numeric:
            value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'adena',4,_lookup)
        else:
            value,reason=paired_word_details(low[:,a:b],high[:,a:b],'adena')
        if value is None:return None,('number_' if numeric else 'context_')+reason
        words.append(value)
    match=PATTERNS['adena'].fullmatch(' '.join(words))
    return (tuple(map(int,match.groups())),'candidate') if match else (None,'grammar')
