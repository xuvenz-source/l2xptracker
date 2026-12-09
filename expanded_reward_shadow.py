"""Evidence-gated expanded XP/Adena comparison; never emits tracked events.

Training records and caches are isolated from the authoritative reader.
No test modules, global index patching, generated shapes, or fuzzy matching.
"""
from functools import lru_cache
import numpy as np
from glyph_core import add_variants,distinct_spellings
from immutable_glyph_index import frozen_index
from paired_glyphs import THRESHOLDS,profile_index,unpack_word_pair,decode_masks_with_index
from paired_reward_glyphs import _reward_geometry,_numeric_position,PATTERNS
from historical_glyph_training import EARLIER_XP,observations
from historical_context_data import observations as context_observations
from targeted_glyph_training import OBSERVATIONS as TARGETED
from fresh_targeted_glyph_data import OBSERVATIONS as FOLLOWUP

@lru_cache(maxsize=1)
def _training():
    # Deduplicate exact pairs across historical batches, retaining all
    # competing labels. Loot profiles are not needed in this reward path.
    groups={'xp':{},'adena':{}}
    for source,profile,label,h,w,lo,hi in (
        *tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP),
        *tuple(observations(profiles=groups)),*tuple(context_observations()),*TARGETED,*FOLLOWUP):
        if profile in groups:groups[profile][(label,h,w,lo,hi)]=None
    return {k:tuple(v) for k,v in groups.items()}

@lru_cache(maxsize=8)
def expanded_index(profile,threshold,height):
    original=profile_index(profile,threshold,height)
    additions={}
    j=THRESHOLDS[profile].index(threshold)
    for label,h,w,lo,hi in _training()[profile]:
        add_variants(additions,{label:((h,w,(lo,hi)[j]),)},height)
    return frozen_index(original,additions,preserve_existing=False)

@lru_cache(maxsize=512)
def _shadow_word(profile,h,w,low_bits,high_bits,numeric):
    low,high=unpack_word_pair(h,w,low_bits,high_bits)
    value,reason=decode_masks_with_index(low,high,profile,4 if numeric else 3,expanded_index)
    if numeric or value is not None or reason not in ('no_common_segmentation','ambiguous_segmentation'):
        return value,reason
    # Reuse the very same arrays for contextual comparison; no second unpack.
    # Both masks have intact edges and nested geometry from the strict gate.
    t1,t2=THRESHOLDS[profile]
    one=distinct_spellings(low,expanded_index(profile,t1,h),ordered_widths=True)
    two=distinct_spellings(high,expanded_index(profile,t2,h),ordered_widths=True)
    if len(one)>1 or len(two)>1:return None,'independent_ambiguous'
    if not one or not two:return None,'independent_missing'
    if one!=two:return None,'independent_conflict'
    if not any(c.isascii() and c.isalpha() for c in one[0]):return None,'not_contextual'
    return one[0],'independent_agreement'

def word_details(low,high,profile,*,numeric=False):
    if profile not in ('xp','adena'):return None,'unsupported_profile'
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if low.ndim!=2 or low.shape!=high.shape:return None,'geometry'
    h,w=low.shape
    if h not in (9,12) or not 1<=w<=128:return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    return _shadow_word(profile,h,w,np.packbits(low).tobytes(),np.packbits(high).tobytes(),numeric)

def candidate_details(row,profile,*,_geometry_for=None):
    geometry,reason=_reward_geometry(row,profile) if _geometry_for is None else _geometry_for()
    if geometry is None:return None,reason
    low,high,spans=geometry
    words=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position(profile,i)
        value,reason=word_details(low[:,a:b],high[:,a:b],profile,numeric=numeric)
        if value is None:return None,('number_' if numeric else 'context_')+reason
        words.append(value)
    match=PATTERNS[profile].fullmatch(' '.join(words))
    if match is None:return None,'grammar'
    return tuple(map(int,match.groups())),'candidate'

def cache_summary():
    info=_shadow_word.cache_info()
    indexes=expanded_index.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize,
                index_entries=indexes.currsize,index_capacity=indexes.maxsize)
