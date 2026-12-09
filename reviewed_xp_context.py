"""Offline 0902 row-01 context-only glyph experiment.

Exact visually reviewed lower-threshold isolated spans in 'have' and
'XP'. The upper threshold already spells both words independently.
Different low/high boundaries remain independent spellings, never a
new common-segmentation witness. No numeric index change or live import.
"""
from functools import lru_cache
from glyph_core import distinct_spellings
from immutable_glyph_index import frozen_index
from paired_glyphs import profile_index,paired_word_details,nested_word_masks
from contextual_words import contextual_details
from paired_reward_glyphs import _reward_geometry,_numeric_position,PATTERNS

# Normalized full 12-pixel body; manually reviewed isolated low-mask runs.
RECORDS=(('v',6,'00085049000c000000'),('X',5,'0454e23951000000'),
         ('P',5,'e423197210800000'))

@lru_cache(maxsize=1)
def lower_context_index():
    base=profile_index('xp',235,12)
    additions={}
    for label,width,raw in RECORDS:
        bits=bytes.fromhex(raw)
        existing=base.get(width,{}).get(bits)
        if existing is not None and existing!={label}:continue
        additions.setdefault(width,{}).setdefault(bits,set()).add(label)
    return frozen_index(base,additions,preserve_existing=True)

def context_word(low,high):
    # Baseline verified reads retain their original behavior.
    word,reason=contextual_details(low,high,'xp')
    if word is not None:return word,reason
    if reason!='independent_missing':return None,reason
    masks,why=nested_word_masks(low,high)
    if masks is None:return None,why
    low,high=masks
    if low.shape[0]!=12 or not all(m[:,0].any() and m[:,-1].any() for m in masks):
        return None,'geometry'
    # Only fill missing lower coverage with exact isolated records; upper
    # remains original, unique, and independent. No reference word is used.
    if distinct_spellings(low,profile_index('xp',235,12),ordered_widths=True):
        return None,'baseline_low_available'
    upper=distinct_spellings(high,profile_index('xp',245,12),ordered_widths=True)
    if len(upper)!=1:return None,'upper_not_unique'
    lower=distinct_spellings(low,lower_context_index(),ordered_widths=True)
    if len(lower)!=1:return None,'reviewed_lower_not_unique'
    if lower!=upper:return None,'independent_conflict'
    if not lower[0].isascii() or not lower[0].isalpha():return None,'not_contextual'
    return lower[0],'reviewed_independent_agreement'

def candidate(row,*,_geometry_for=None):
    geometry,reason=_reward_geometry(row,'xp') if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry;words=[]
    for i,(a,b) in enumerate(spans):
        if _numeric_position('xp',i):
            value,reason=paired_word_details(low[:,a:b],high[:,a:b],'xp',max_gap=4)
        else:value,reason=context_word(low[:,a:b],high[:,a:b])
        if value is None:return None,('number_' if _numeric_position('xp',i) else 'context_')+reason
        words.append(value)
    match=PATTERNS['xp'].fullmatch(' '.join(words))
    return (tuple(map(int,match.groups())),'candidate') if match else (None,'grammar')
