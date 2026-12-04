"""Localize unresolved tokens in the fresh 13:39 diagnostic cohort.

Use only known, visually transcribed name/amount labels and fixed grammar
tokens. Never learn from this cohort or select a candidate using labels.
The Adena acquisition verb is not retained in the reference, so omit it.
"""
from collections import Counter
from unittest.mock import patch
import paired_glyphs as paired
from chat_native import parts
from paired_reward_glyphs import _reward_geometry,_numeric_position
from contextual_glyph_replay import contextual_details
from glyph_gap_audit import audit_pair
from bundle_06344_1339_replay import cases,reward_row
from historical_glyph_batch2 import build_indexes
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations
from targeted_glyph_training import OBSERVATIONS
from fresh_targeted_glyph_data import OBSERVATIONS as FOLLOWUP

def reference_tokens(profile,label):
    if profile=='xp':
        return dict(enumerate(('You','have','acquired',str(label[0]),'XP','and',str(label[1]),'SP.')))
    if profile=='adena':
        return {0:'You',1:'have',3:str(label[0]),4:'Adena.'}
    if profile=='item':
        return dict(enumerate(label.split()))
    return {}

def token_geometry(profile,low,high):
    if profile=='item':
        spans=parts(low,4)
        if not spans or spans!=parts(high,4):return None,'word_bounds'
        if not all(4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
            return None,'word_spacing'
        return (low,high,spans),'layout_verified'
    return _reward_geometry(reward_row(profile,low,high),profile)

def run_fresh_gap_audit(*,followup=False):
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())+OBSERVATIONS
    if followup:entries+=FOLLOWUP
    indexes,_=build_indexes(entries)
    original=paired.profile_index
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else original(*key)
    details=[];skipped=[];counts=Counter();numeric=Counter()
    paired._paired_packed.cache_clear()
    try:
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            for row,profile,label,low,high in cases():
                geometry,why=token_geometry(profile,low,high)
                if geometry is None:
                    skipped.append(dict(row=row,profile=profile,reason=why))
                    continue
                low,high,spans=geometry
                reference=reference_tokens(profile,label)
                if any(i>=len(spans) for i in reference) or (profile=='item' and len(spans)!=len(reference)):
                    skipped.append(dict(row=row,profile=profile,reason='reference_layout'))
                    continue
                for i,(a,b) in enumerate(spans):
                    lo,hi=low[:,a:b],high[:,a:b]
                    is_number=profile!='item' and _numeric_position(profile,i)
                    if is_number:
                        value,reason=paired.paired_word_details(lo,hi,profile,max_gap=4)
                    else:
                        value,reason=contextual_details(lo,hi,profile)
                    expected=reference.get(i)
                    if expected is None:
                        counts['unlabelled']+=1
                        if value is None:skipped.append(dict(row=row,profile=profile,position=i,reason='unlabelled_token'))
                        continue
                    outcome='abstain' if value is None else 'correct' if value==expected else 'wrong'
                    counts[outcome]+=1
                    if is_number:numeric[outcome]+=1
                    if outcome=='correct':continue
                    audit=audit_pair(lo,hi,profile,expected,lookup)
                    # An isolated unreadable digit cannot provide a verified
                    # prefix or suffix. Preserve its entire bounded token as
                    # a review location, not a proposed character variant.
                    if is_number and len(expected)==1:
                        for threshold in ('low','high'):
                            report=audit.get(threshold,{})
                            if report.get('status')=='unlocated':
                                audit[threshold]=dict(status='unverified_single_token',start=0,stop=hi.shape[1])
                    details.append(dict(row=row,profile=profile,position=i,
                        role='number' if is_number else 'name' if profile=='item' else 'context',
                        expected=expected,candidate=value,reason=reason,outcome=outcome,
                        audit=audit))
    finally:
        paired._paired_packed.cache_clear()
    return dict(scope='Offline threshold-gap suggestions only, on a fresh source cohort excluded from training. Numeric verification remains strict; independent threshold suggestions are not numeric votes.',
                followup=followup,token_outcomes=dict(counts),numeric_outcomes=dict(numeric),
                unresolved_tokens=len(details),details=details,skipped=skipped)
