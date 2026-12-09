"""Evidence-gated comparison of four manually reviewed 0.63.54 digit masks.

Not a credit reader. No training modules, raw captures or runtime learning.
Each shape has one training row and no leave-one-row-out recovery. Keep
the additions out of the ordinary and pooled indexes until independent
new gameplay supports them.
"""
from functools import lru_cache
from immutable_glyph_index import frozen_index
from paired_glyphs import profile_index,decode_masks_with_index,paired_word_details
from paired_reward_glyphs import _reward_geometry,PATTERNS,_numeric_position

# Exact nine-row, threshold 180 masks, confirmed by CI 48121449838.
# (label, width, packed hex, original 1716 evidence row)
DIGITS=(('0',5,'74a318c63370',6),('8',5,'74e3b74e3370',3),
        ('0',5,'76e318c63b70',4),('9',6,'7b286185f04270',1))

@lru_cache(maxsize=1)
def numeric_index():
    original=profile_index('adena',180,9)
    additions={}
    for label,w,bits,_ in DIGITS:
        key=bytes.fromhex(bits)
        bucket=additions.setdefault(w,{})
        # A later baseline corpus change must never overwrite a conflict.
        if key not in bucket:bucket[key]=frozenset((label,))
    return frozen_index(original,additions,preserve_existing=True)

def _lookup(profile,t,h):
    if (profile,t,h)==('adena',180,9):return numeric_index()
    return profile_index(profile,t,h)

def numeric_candidate(row,*,_geometry_for=None,alternate_context=False):
    """Exact paired numeric slots; optional offline context-only comparison.

    The live shadow keeps alternate_context=False. The offline combined
    reader may use independent exact context spellings, but never for a
    numeric token. Neither path authorizes rewards.
    """
    geometry,reason=_reward_geometry(row,'adena') if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry
    words=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position('adena',i)
        if numeric:
            value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'adena',4,_lookup)
        elif alternate_context:
            from contextual_words import contextual_details
            value,reason=contextual_details(low[:,a:b],high[:,a:b],'adena')
        else:
            value,reason=paired_word_details(low[:,a:b],high[:,a:b],'adena')
        if value is None:return None,('number_' if numeric else 'context_')+reason
        words.append(value)
    match=PATTERNS['adena'].fullmatch(' '.join(words))
    return (tuple(map(int,match.groups())),'candidate') if match else (None,'grammar')

# Exact 12-row name shapes observed in the four annotated badge rows.
# The full training replay recovered three rows with context-only prefix
# comparison. The Black first word was not annotated; it stays unknown.
NAMES=(
    (180,'C',6,'3d08208208103c0000',(7,)),
    (180,'C',6,'3d18208208103c0000',(12,)),
    (180,'C',6,'3d18208208113c0000',(13,15)),
    (180,'B',6,'f228a2f21863f80000',(7,12)),
    (180,'B',6,'f228a2f23863f80000',(15,)),
    (180,'B',6,'f228a6f23863f80000',(13,)),
    (180,'R',6,'f228a6f24922840000',(12,)),
    (180,'R',6,'f228a6f249a28c0000',(7,)),
    (195,'g',5,'001f18c6317842e0',(7,12)),
    (195,'C',6,'3d08208208103c0000',(7,12,13,15)),
    (195,'B',6,'f228a0f21863f00000',(7,)),
    (195,'B',6,'f228a0f21863f80000',(12,)),
    (195,'B',6,'f228a2f21863f80000',(15,)),
    (195,'B',6,'f228a2f23863f80000',(13,)),
    (195,'R',6,'f228a2f24922840000',(12,)),
    (195,'R',6,'f228a6f24922840000',(7,)),
)

@lru_cache(maxsize=2)
def name_index(threshold):
    if threshold not in (180,195):raise ValueError('Unsupported yellow threshold')
    original=profile_index('adena',threshold,12)
    additions={}
    for t,label,w,bits,_ in NAMES:
        if t!=threshold:continue
        bucket=additions.setdefault(w,{})
        key=bytes.fromhex(bits)
        if key not in bucket:bucket[key]=frozenset((label,))
    return frozen_index(original,additions,preserve_existing=True)

def _name_lookup(profile,t,h):
    if profile=='adena' and h==12:return name_index(t)
    return profile_index(profile,t,h)

def name_candidate(row,*,_layout_for=None):
    """Compare exact yellow singular acquisition, never choose a credited name."""
    from shared_item import _aligned_item_layout,_singular_line
    from contextual_words import contextual_details
    from item_quantity import claim
    layout=_aligned_item_layout(row,'adena') if _layout_for is None else _layout_for()
    if layout is None:return None,'layout'
    low,high,spans=layout
    if low.shape[0]!=12:return None,'height'
    if not 4<=len(spans)<=20:return None,'word_count'
    words=[]
    for i,(a,b) in enumerate(spans):
        lo,hi=low[:,a:b],high[:,a:b]
        if i<3:value,reason=contextual_details(lo,hi,'adena')
        else:value,reason=decode_masks_with_index(lo,hi,'adena',3,_name_lookup)
        if value is None:return None,('context_' if i<3 else 'name_')+reason
        words.append(value)
    line=' '.join(words);parsed=claim(line)
    if _singular_line('adena',(line,parsed)) is None:return None,'grammar'
    return parsed[1],'candidate'
