"""Offline independent leading-stack recognition experiment.

Unlike the existing strict shadow, starts from the image, not a pooled
candidate or OCR text. The numeric token is always strict same-profile
paired segmentation. No candidate, token, or failure reason authorizes
loot. Only personal, complete, leading-quantity messages are in scope.
"""
from collections import Counter
from unittest.mock import patch
import re
import numpy as np
from chat_native import parts
from shared_item import _item_masks, item_candidate, strict_stack_checks
import paired_glyphs as paired
from contextual_glyph_replay import contextual_details
from historical_glyph_batch2 import build_indexes,classify
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations
from targeted_glyph_data import OBSERVATIONS

NUMBER=re.compile(r'[1-9][0-9]{0,8}')
NAME=re.compile(r"[A-Za-z]+(?:'s)?(?: [A-Za-z]+(?:'s)?)*")

def stack_geometry(row,profile):
    if profile not in ('item','adena'):return None,'unsupported_profile'
    if (getattr(row,'ndim',None)!=3 or row.shape[2]!=3
            or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048):
        return None,'geometry'
    bodies=[]
    for mask in _item_masks(row,profile):
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return None,'edge_pixels'
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or ys[-1]-ys[0]+1 not in (9,12):
            return None,'glyph_height'
        bodies.append((int(ys[0]),mask[ys[0]:ys[-1]+1]))
    (y1,low),(y2,high)=bodies
    if y1!=y2 or low.shape!=high.shape or np.any(high & ~low):
        return None,'threshold_geometry'
    spans=parts(low,4)
    if not 5<=len(spans)<=20:return None,'word_count'
    if spans!=parts(high,4):return None,'word_bounds'
    if not all(4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
        return None,'word_spacing'
    return (low,high,spans),'layout_verified'

def candidate_details(row,profile):
    """Return (complete claim, diagnostic numeric token, fixed reason).

    A numeric token can exist in an incomplete or currency line. It is
    deliberately NOT described as a verified item quantity in that case.
    The complete claim, if any, is (recipient, exact name, quantity).
    """
    geometry,reason=stack_geometry(row,profile)
    if geometry is None:return None,None,reason
    low,high,spans=geometry
    def context(i):
        a,b=spans[i]
        return contextual_details(low[:,a:b],high[:,a:b],profile)
    # Exact spellings first, grammar afterwards. No expected word is
    # passed into the decoder to disambiguate or guess a label.
    prefix=[]
    for i in range(3):
        value,reason=context(i)
        if value is None:return None,None,'prefix_'+reason
        prefix.append(value)
    if prefix[:2]!=['You','have'] or prefix[2] not in ('earned','obtained'):
        return None,None,'prefix_grammar'
    a,b=spans[3]
    text,reason=paired.paired_word_details(low[:,a:b],high[:,a:b],profile)
    if text is None:return None,None,'number_'+reason
    if NUMBER.fullmatch(text) is None:return None,None,'number_grammar'
    amount=int(text)
    names=[]
    for i in range(4,len(spans)):
        value,reason=context(i)
        if value is None:return None,amount,'name_'+reason
        names.append(value)
    if not names[-1].endswith('.'):return None,amount,'terminal_punctuation'
    names[-1]=names[-1][:-1]
    name=' '.join(names)
    if NAME.fullmatch(name) is None:return None,amount,'name_grammar'
    if re.search(r'\bAdena\b',name,re.I):return None,amount,'currency'
    return ('You',name,amount),amount,'candidate'

def fixture_cases():
    """Existing labelled, overlapping repository fixtures, not new ground truth."""
    from test_stack_shadow import stacks
    from test_yellow_stack_06319 import rows as yellow_rows
    from test_loot_06325 import rows as loot_rows
    from item_quantity import claim
    for i,(line,amount,row) in enumerate(stacks()):
        status,value=claim(line)
        if status!='explicit' or value[2]!=amount:raise ValueError('Stack fixture label')
        yield '06319_stack_'+str(i),'adena',row,value,amount
    for i,line,row in yellow_rows():
        if i==7:continue # already included by stacks()
        yield '06319_control_'+str(i),'adena',row,None,None
    for i,line,profile,row in loot_rows():
        status,value=claim(line)
        if status=='explicit' and value[0]=='You':
            yield '06325_stack_'+str(i),profile,row,value,value[2]

def negative_rows(cases):
    for source,profile,row,expected,_ in cases:
        if expected is None:continue
        geometry,_=stack_geometry(row,profile)
        if geometry is None:continue
        _,_,spans=geometry
        yield source,profile,'clipped',row[:,spans[0][0]:]
        damaged=row.copy();damaged[0,spans[0][0]]=(0,255,0) if profile=='item' else (255,255,0)
        yield source,profile,'edge',damaged
        wrong=row.copy();wrong[:,:,1]=0
        yield source,profile,'colour',wrong
        # Preserve the original pixels/gaps, replace amount by alphabetic
        # prefix word. Never assume a randomly damaged digit is invalid.
        order=list(range(len(spans)));order[3]=0
        chunks=[np.zeros((row.shape[0],4,3),row.dtype)]
        for i,j in enumerate(order):
            a,b=spans[j];chunks.append(row[:,a:b])
            if i+1<len(order):
                gap=spans[i+1][0]-spans[i][1]
                chunks.append(np.zeros((row.shape[0],gap,3),row.dtype))
        chunks.append(np.zeros((row.shape[0],4,3),row.dtype))
        yield source,profile,'word_in_number',np.concatenate(chunks,axis=1)

def run_stack_replay():
    cases=list(fixture_cases())
    negatives=list(negative_rows(cases))
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())+OBSERVATIONS
    indexes,_=build_indexes(entries)
    original=paired.profile_index
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else original(*key)
    baseline=[]
    for source,p,row,expected,quantity in cases:
        pooled=item_candidate(row,p)
        full,amount=strict_stack_checks(row,p,pooled)
        value=pooled[1][1] if full is not None and pooled is not None else None
        baseline.append(dict(source=source,profile=p,candidate=value,amount_token=amount,
            outcome=('correct_reject' if value is None else 'false_accept') if expected is None else classify(value,expected),
            amount_outcome=None if quantity is None else classify(amount,quantity)))
    def evaluate():
        details=[]
        for source,p,row,expected,quantity in cases:
            value,amount,reason=candidate_details(row,p)
            details.append(dict(source=source,profile=p,candidate=value,amount_token=amount,reason=reason,
                outcome=('correct_reject' if value is None else 'false_accept') if expected is None else classify(value,expected),
                amount_outcome=None if quantity is None else classify(amount,quantity)))
        controls=[]
        for source,p,variant,row in negatives:
            value,amount,reason=candidate_details(row,p)
            controls.append(dict(source=source,profile=p,variant=variant,reason=reason,
                outcome='correct_reject' if value is None else 'false_accept',
                numeric_token_present=amount is not None))
        return details,controls
    paired._paired_packed.cache_clear()
    try:
        native,native_controls=evaluate()
        paired._paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            expanded,expanded_controls=evaluate()
    finally:
        paired._paired_packed.cache_clear()
    def summary(rows):
        return dict(cases=len(rows),outcomes=dict(Counter(r['outcome'] for r in rows)),
            positive_amount_tokens=dict(Counter(r['amount_outcome'] for r in rows if r['amount_outcome'] is not None)),
            details=rows)
    return dict(scope='Offline complete leading-stack candidates on overlapping historical fixtures; numeric tokens are not item claims. Structural controls are synthetic. No live acceptance changes.',
                existing_pooled_gate=summary(baseline),independent_base=summary(native),independent_expanded=summary(expanded),
                synthetic_controls={name:dict(cases=len(rows),outcomes=dict(Counter(r['outcome'] for r in rows)),details=rows)
                    for name,rows in (('base',native_controls),('expanded',expanded_controls))})
