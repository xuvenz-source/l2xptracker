"""Targeted missing-character and green quantity replay, offline only.

Uses historical profile overlays; no changes to live item verification,
no quantity inference, no contextual alternative for numeric fields.
"""
from collections import Counter,defaultdict
from unittest.mock import patch
import re
import numpy as np
import paired_glyphs as paired
from glyph_gap_audit import audit_mask
from glyph_core import distinct_spellings
from contextual_glyph_replay import contextual_details,reward_details,structural_negatives
from historical_glyph_batch2 import build_indexes,reward_cases,word_cases,unpack,classify
from historical_glyph_replay import validation_rows
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations
from targeted_glyph_data import OBSERVATIONS,QUANTITY_VALIDATION

def quantity_details(low,high):
    """Exact green number candidate only; a token is not a loot claim."""
    value,reason=paired.paired_word_details(low,high,'item')
    if value is None:return None,reason
    if re.fullmatch(r'[1-9][0-9]{0,8}',value) is None:return None,'quantity_grammar'
    return int(value),'candidate'

def quantity_diagnosis(low,high,expected,*,lookup=None):
    """Explain individual threshold evidence, never return a quantity vote."""
    lookup=paired.profile_index if lookup is None else lookup
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if (low.ndim!=2 or low.shape!=high.shape or low.shape[0] not in (9,12)
            or not 1<=low.shape[1]<=128 or np.any(high & ~low)):
        return dict(status='geometry')
    if not all(mask[:,0].any() and mask[:,-1].any() for mask in (low,high)):
        return dict(status='boundary')
    label=str(expected)
    if not re.fullmatch(r'[1-9][0-9]{0,8}',label):return dict(status='invalid_reference')
    reads=[]
    for mask,t in zip((low,high),paired.THRESHOLDS['item']):
        index=lookup('item',t,mask.shape[0])
        spelling=distinct_spellings(mask,index,ordered_widths=True)
        if len(spelling)>1:state='ambiguous'
        elif not spelling:state='missing'
        elif spelling[0]==label:state='matches_reference'
        else:state='conflicting_spelling'
        # Include only offline diagnostic outcomes; never turn an
        # independently read numeric spelling into a candidate.
        gap=audit_mask(mask,index,label)
        if gap['status']=='unlocated' and len(label)==1 and not spelling:
            gap=dict(status='unverified_single_token',start=0,stop=mask.shape[1])
        reads.append(dict(threshold=t,reference_state=state,gap=gap))
    return dict(status='threshold_reports',thresholds=reads)

def distinct_quantity_summary(cases,details):
    """Group identical paired foreground masks, retaining source counts.

    A conflicting reference is not a usable accuracy case. Never choose
    a majority label or silently count multiple identical masks as new
    evidence. Keys remain local and are not exported in the report.
    """
    if len(cases)!=len(details):raise ValueError('Quantity replay mismatch')
    groups=defaultdict(list)
    for (source,expected,lo,hi),detail in zip(cases,details):
        if source!=detail['source'] or expected!=detail['expected']:
            raise ValueError('Quantity replay label mismatch')
        groups[(lo.shape,lo.tobytes(),hi.tobytes())].append(detail)
    counts=Counter();conflicts=[]
    for rows in groups.values():
        if len({r['expected'] for r in rows})!=1:
            counts['conflicting_reference']+=1
            conflicts.append([r['source'] for r in rows])
        elif len({r['outcome'] for r in rows})!=1:
            counts['inconsistent_replay']+=1
        else:counts[rows[0]['outcome']]+=1
    return dict(source_rows=len(cases),distinct_pairs=len(groups),outcomes=dict(counts),
                conflicting_reference_sources=conflicts)

def run_targeted_replay():
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())
    before,_=build_indexes(entries)
    after,changes=build_indexes(entries+OBSERVATIONS)
    original=paired.profile_index
    rewards=list(reward_cases())+list(validation_rows())
    words=list(word_cases())
    quantities=[(s,int(label),unpack(h,w,lo),unpack(h,w,hi)) for s,label,h,w,lo,hi in QUANTITY_VALIDATION]
    negatives=list(structural_negatives(rewards))
    def evaluate(indexes):
        def lookup(p,t,h):
            key=(p,t,h)
            return indexes[key] if key in indexes else original(*key)
        paired._paired_packed.cache_clear()
        results={}
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            details=[]
            for s,p,row,expected in rewards:
                candidate,reason,_=reward_details(row,p,alternate=True)
                details.append(dict(source=s,profile=p,expected=expected,candidate=candidate,
                                    reason=reason,outcome=classify(candidate,expected)))
            results['rewards']=details
            details=[]
            for s,p,expected,lo,hi in words:
                candidate,reason=contextual_details(lo,hi,p)
                details.append(dict(source=s,profile=p,expected=expected,candidate=candidate,
                                    reason=reason,outcome=classify(candidate,expected)))
            results['words']=details
            details=[]
            for s,expected,lo,hi in quantities:
                candidate,reason=quantity_details(lo,hi)
                details.append(dict(source=s,expected=expected,candidate=candidate,
                                    reason=reason,outcome=classify(candidate,expected),
                                    diagnostic=quantity_diagnosis(lo,hi,expected) if candidate is None else None))
            results['quantities']=details
            details=[]
            for s,p,variant,row in negatives:
                candidate,reason,_=reward_details(row,p,alternate=True)
                details.append(dict(source=s,profile=p,variant=variant,candidate=candidate,
                                    reason=reason,outcome='correct_reject' if candidate is None else 'false_accept'))
            results['synthetic_negatives']=details
        return results
    try:
        prior=evaluate(before)
        expanded=evaluate(after)
    finally:
        paired._paired_packed.cache_clear()
    def summary(data):
        return {name:dict(cases=len(rows),outcomes=dict(Counter(r['outcome'] for r in rows)))
                for name,rows in data.items()}
    return dict(scope='Targeted offline overlay. Source rows are separate; target glyphs were selected using earlier replay failures, so recovered cases are regression checks, not unbiased accuracy. Quantity masks can repeat across source rows; no full loot claim is verified.',
                observations=len(OBSERVATIONS),quantity_source_rows=len(quantities),
                distinct_quantity_pairs=len({(lo.shape,lo.tobytes(),hi.tobytes()) for _,_,lo,hi in quantities}),
                previous=summary(prior),expanded=summary(expanded),
                distinct_quantity_outcomes={'previous':distinct_quantity_summary(quantities,prior['quantities']),
                                           'expanded':distinct_quantity_summary(quantities,expanded['quantities'])},
                transitions={name:dict(Counter(a['outcome']+'->'+b['outcome']
                    for a,b in zip(prior[name],rows))) for name,rows in expanded.items()},
                details=expanded,index_changes=changes)
