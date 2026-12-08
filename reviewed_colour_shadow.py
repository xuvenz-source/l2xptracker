"""Evidence-only blue and green comparison of manually reviewed glyphs.

The 0.63.54 1529 cohort verifies four withheld blue rows and Animal Skin
in training replay. Two blue rows recover without their own annotation;
the recording is still shared, so no reward authority is added.
"""
from functools import lru_cache
from immutable_glyph_index import frozen_index
from paired_glyphs import profile_index,decode_masks_with_index,paired_word_details

# profile, threshold, height, label, width, packed bits, source row IDs.
# CI 48124018401 confirmed exact training and control outcomes.
RECORDS=(
    ('consumable',230,9,'S',6,'7a082038104070',(('1529',2),)),
    ('consumable',250,9,'s',5,'001d08302170',(('1529',5),('1529',6))),
    ('consumable',250,9,'G',7,'1c800408f060a13c',(('1529',4),)),
    ('item',230,9,'S',6,'3a082030104070',(('1529',8),)),
    ('item',250,9,'S',6,'3a082030004070',(('1529',8),)),
)

@lru_cache(maxsize=4)
def colour_index(profile,threshold):
    if profile not in ('item','consumable') or threshold not in (230,250):
        raise ValueError('Unsupported reviewed colour profile')
    base=profile_index(profile,threshold,9)
    additions={}
    for p,t,h,label,w,bits,_ in RECORDS:
        if (p,t,h)!=(profile,threshold,9):continue
        additions.setdefault(w,{}).setdefault(bytes.fromhex(bits),set()).add(label)
    return frozen_index(base,additions,preserve_existing=True)

def lookup(profile,t,h):
    if h==9 and profile in ('item','consumable'):return colour_index(profile,t)
    return profile_index(profile,t,h)

def blue_candidate(row,*,_layout_for=None):
    from shared_consumable import _blue_layout,canonical_candidate
    geometry=_blue_layout(row) if _layout_for is None else _layout_for()
    if geometry is None:return None,'layout'
    low,high,lo,hi=geometry
    if lo!=hi:return None,'word_bounds'
    if low.shape[0]!=9:return None,'height'
    words=[]
    for i,(a,b) in enumerate(lo):
        if i==0:
            value,reason=paired_word_details(low[:,a:b],high[:,a:b],'consumable')
        else:
            value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'consumable',3,lookup)
        if value is None:return None,reason
        words.append(value)
    candidate=canonical_candidate(' '.join(words))
    return candidate,'candidate' if candidate is not None else 'grammar'

def green_candidate(row,*,_layout_for=None):
    from shared_item import _aligned_item_layout,_singular_line
    from contextual_words import contextual_details
    from item_quantity import claim
    geometry=_aligned_item_layout(row,'item') if _layout_for is None else _layout_for()
    if geometry is None:return None,'layout'
    low,high,spans=geometry
    if low.shape[0]!=9:return None,'height'
    if not 4<=len(spans)<=20:return None,'word_count'
    words=[]
    for i,(a,b) in enumerate(spans):
        if i<3:value,reason=contextual_details(low[:,a:b],high[:,a:b],'item')
        else:value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'item',3,lookup)
        if value is None:return None,('context_' if i<3 else 'name_')+reason
        words.append(value)
    line=' '.join(words);parsed=claim(line)
    if _singular_line('item',(line,parsed)) is None:return None,'grammar'
    return parsed[1],'candidate'
