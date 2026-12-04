"""Offline contextual exact-spelling experiment, never a tracker event source.

Keep numeric fields on the strict common-boundary decoder. Independently
segment contextual masks only when that decoder cannot verify a word.
No dictionary guessing, fuzzy matching, grammar-based label selection or
threshold changes. Two exact unique spellings must agree.
"""
from collections import Counter
import numpy as np
from unittest.mock import patch
from glyph_core import distinct_spellings
import paired_glyphs as paired
from paired_reward_glyphs import _reward_geometry,_numeric_position,PATTERNS
from historical_glyph_batch2 import build_indexes,reward_cases,word_cases,classify,unpack
from historical_context_data import observations as contextual_observations
from historical_glyph_batch2_data import observations
from historical_glyph_evidence import OBSERVATIONS as EARLIER_XP
from historical_glyph_replay import validation_rows

def contextual_details(low,high,profile):
    """Return candidate, reason. Structural or conflicting reads stay unknown."""
    value,reason=paired.paired_word_details(low,high,profile)
    if value is not None:return value,'strict'
    if reason not in ('no_common_segmentation','ambiguous_segmentation'):
        return None,reason
    context=paired._anchor_context(low,high,profile)
    if context is None:return None,'geometry'
    low,high,_,_,a,b,_=context
    one=distinct_spellings(low,a,ordered_widths=True)
    two=distinct_spellings(high,b,ordered_widths=True)
    if len(one)>1 or len(two)>1:return None,'independent_ambiguous'
    if not one or not two:return None,'independent_missing'
    if one!=two:return None,'independent_conflict'
    # Never use the alternate path for numeric or punctuation-only fields.
    if not any(c.isascii() and c.isalpha() for c in one[0]):
        return None,'not_contextual'
    return one[0],'independent_agreement'

def reward_details(row,profile,*,alternate=False):
    """Return numeric candidate, reason and every token's diagnostic result."""
    geometry,reason=_reward_geometry(row,profile)
    if geometry is None:return None,reason,()
    low,high,spans=geometry
    tokens=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position(profile,i)
        l,h=low[:,a:b],high[:,a:b]
        if alternate and not numeric:
            value,reason=contextual_details(l,h,profile)
        else:
            value,reason=paired.paired_word_details(l,h,profile,max_gap=4 if numeric else 3)
        tokens.append((value,reason))
    for i,(value,reason) in enumerate(tokens):
        if value is None:
            return None,('number_' if _numeric_position(profile,i) else 'context_')+reason,tuple(tokens)
    match=PATTERNS[profile].fullmatch(' '.join(v for v,_ in tokens))
    if match is None:return None,'grammar',tuple(tokens)
    return tuple(map(int,match.groups())),'candidate',tuple(tokens)

def numeric_reference(profile,expected):
    return dict(zip((3,6) if profile=='xp' else (3,),map(str,expected)))

def run_context_replay():
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)
    indexes,_=build_indexes(entries)
    new=tuple(contextual_observations())
    expanded,changes=build_indexes(new,base=lambda p,t,h:indexes.get((p,t,h),paired.profile_index(p,t,h)))
    # Capture original before installing patch (fallback must not recurse).
    original=paired.profile_index
    def select_from(selected):
        def select(profile,t,h):
            key=(profile,t,h)
            return selected[key] if key in selected else original(*key)
        return select
    rewards={'batch2_reserved':list(reward_cases()),'earlier_reserved':list(validation_rows())}
    words=list(word_cases())
    def evaluate(alternate):
        result={}
        for name,cases in rewards.items():
            details=[];numeric=Counter();contexts=Counter()
            for source,profile,row,expected in cases:
                value,reason,tokens=reward_details(row,profile,alternate=alternate)
                reference=numeric_reference(profile,expected)
                for i,label in reference.items():
                    observed=tokens[i][0] if tokens else None
                    numeric[classify(observed,label)]+=1
                for i,(v,r) in enumerate(tokens):
                    if i not in reference:contexts[r]+=1
                details.append(dict(source=source,profile=profile,expected=expected,
                                    candidate=value,outcome=classify(value,expected),reason=reason,
                                    tokens=[dict(value=v,reason=r) for v,r in tokens]))
            result[name]=dict(cases=len(cases),outcomes=dict(Counter(x['outcome'] for x in details)),
                              numeric_tokens=dict(numeric),context_reasons=dict(contexts),details=details)
        details=[]
        for source,profile,expected,lo,hi in words:
            value,reason=(contextual_details(lo,hi,profile) if alternate else paired.paired_word_details(lo,hi,profile))
            details.append(dict(source=source,profile=profile,expected=expected,candidate=value,
                                outcome=classify(value,expected),reason=reason))
        result['reserved_words']=dict(cases=len(details),outcomes=dict(Counter(x['outcome'] for x in details)),details=details)
        return result
    def observed_glyphs():
        return dict(Counter(classify(paired.paired_word_details(unpack(h,w,lo),unpack(h,w,hi),p)[0],label)
                            for _,p,label,h,w,lo,hi in new))
    paired._paired_packed.cache_clear()
    try:
        with patch('paired_glyphs.profile_index',side_effect=select_from(indexes)):
            previous=evaluate(False)
            training_before=observed_glyphs()
        paired._paired_packed.cache_clear()
        # The incremental overlay only contains changed profiles; retain
        # previous indexes for other profiles such as items/consumables.
        with patch('paired_glyphs.profile_index',side_effect=select_from({**indexes,**expanded})):
            strict=evaluate(False)
            alternate=evaluate(True)
            training_after=observed_glyphs()
    finally:
        paired._paired_packed.cache_clear()
    transitions={name:dict(Counter(a['outcome']+'->'+b['outcome']
                      for a,b in zip(strict[name]['details'],alternate[name]['details']))) for name in strict}
    return dict(scope='Offline historical overlay. Context only: exact independent spelling agreement may admit different boundaries. Numeric positions retain strict common-boundary verification. Reserved masks may overlap older corpus; not live accuracy.',
                new_observations=dict(Counter(x[1] for x in new)),incremental_index_changes=changes,
                training_replay={'before':training_before,'after':training_after},
                previous=previous,strict=strict,alternate=alternate,transitions=transitions,
                expansion_transitions={name:dict(Counter(a['outcome']+'->'+b['outcome']
                    for a,b in zip(previous[name]['details'],strict[name]['details']))) for name in strict})
