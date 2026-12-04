"""Offline leading quantity/name suffix verification on a new source cohort.

The suffix is not a complete acquisition: it cannot establish a recipient
or authorize loot. A low-mask span is useful to audit numeric abstention,
but a conflicting high-mask layout must never produce a complete suffix.
"""
import re
from collections import Counter
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
from chat_native import parts
from contextual_glyph_replay import contextual_details
from historical_glyph_batch2 import build_indexes,unpack,classify
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations
from targeted_glyph_training import OBSERVATIONS
from fresh_targeted_glyph_data import OBSERVATIONS as FOLLOWUP
from glyph_gap_audit import audit_pair
from snapshot_06345_1621_loot_data import records

def cases(source_records=None):
    for n,p,role,label,h,w,lo,hi in (records() if source_records is None else source_records):
        if role!='loot_suffix' or p not in ('item','adena'):raise ValueError('Unsupported suffix')
        a,b=unpack(h,w,lo),unpack(h,w,hi)
        if np.any(b & ~a):raise ValueError('Non-nested masks')
        yield n,p,tuple(label),a,b

def suffix_details(low,high,profile,*,alternate=False):
    """Return candidate suffix, strict number token, reason and token details."""
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if (profile not in ('item','adena') or low.ndim!=2 or low.shape!=high.shape
            or low.shape[0] not in (9,12) or not 1<=low.shape[1]<=128
            or np.any(high & ~low)):
        return None,None,'geometry',()
    if not low[:,0].any() or not low[:,-1].any():return None,None,'boundary',()
    spans=parts(low,4)
    if not 2<=len(spans)<=17:return None,None,'word_count',()
    if not all(4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
        return None,None,'word_spacing',()
    a,b=spans[0]
    # Strict shared boundaries, including both outer ink columns, even
    # for diagnostic amounts. Never use contextual spelling consensus.
    value,why=paired.paired_word_details(low[:,a:b],high[:,a:b],profile)
    amount=int(value) if value is not None and re.fullmatch(r'[1-9][0-9]{0,8}',value) else None
    tokens=[(value,why)]
    if spans!=parts(high,4):return None,amount,'word_bounds',tuple(tokens)
    read=contextual_details if alternate else paired.paired_word_details
    for a,b in spans[1:]:
        tokens.append(read(low[:,a:b],high[:,a:b],profile))
    if amount is None:return None,None,'number_unverified',tuple(tokens)
    if any(v is None for v,_ in tokens[1:]):return None,amount,'name_unverified',tuple(tokens)
    name=' '.join(v for v,_ in tokens[1:])
    if re.fullmatch(r"[A-Za-z]+(?:'s)?(?: [A-Za-z]+(?:'s)?)*\.",name) is None:
        return None,amount,'name_grammar',tuple(tokens)
    if re.search(r'\bAdena\b',name,re.I):return None,amount,'currency',tuple(tokens)
    return (amount,name),amount,'candidate',tuple(tokens)

def run_snapshot_loot(cohort=None):
    cohort=list(cases() if cohort is None else cohort)
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())+OBSERVATIONS+FOLLOWUP
    indexes,_=build_indexes(entries)
    original=paired.profile_index
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else original(*key)
    def evaluate(alternate):
        rows=[]
        for n,p,label,lo,hi in cohort:
            candidate,amount,reason,tokens=suffix_details(lo,hi,p,alternate=alternate)
            spans=parts(lo,4);diagnostic=[]
            reference=[str(label[0]),*label[1].split()]
            if len(spans)==len(reference):
                for i,((a,b),expected) in enumerate(zip(spans,reference)):
                    value,why=tokens[i] if i<len(tokens) else (None,'not_reached')
                    if value!=expected:
                        diagnostic.append(dict(position=i,expected=expected,reason=why,
                            audit=audit_pair(lo[:,a:b],hi[:,a:b],p,expected,paired.profile_index)))
            rows.append(dict(row=n,profile=p,expected=label,candidate=candidate,amount_token=amount,
                outcome=classify(candidate,label),amount_outcome=classify(amount,label[0]),
                reason=reason,diagnostics=diagnostic))
        return dict(cases=len(rows),outcomes=dict(Counter(r['outcome'] for r in rows)),
                    amount_outcomes=dict(Counter(r['amount_outcome'] for r in rows)),details=rows)
    paired._paired_packed.cache_clear()
    try:
        baseline=evaluate(False)
        paired._paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            expanded=evaluate(True)
    finally:paired._paired_packed.cache_clear()
    return dict(scope='Fresh quantity/name suffixes, no recipient or acquisition prefix retained. No learning, numeric gates unchanged. Historical glyph overlap possible; not full item-event accuracy.',
                source_rows=len(cohort),distinct_pairs=len({(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in cohort}),
                baseline=baseline,expanded=expanded)
