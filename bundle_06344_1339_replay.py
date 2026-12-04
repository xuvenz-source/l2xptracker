"""New 13:39 UTC bundle replay; never learns from this validation cohort."""
from collections import Counter,defaultdict
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
from chat_native import parts
from contextual_glyph_replay import reward_details,contextual_details,numeric_reference
from historical_glyph_batch2 import build_indexes,classify
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations
from targeted_glyph_data import OBSERVATIONS
from fresh_targeted_glyph_data import OBSERVATIONS as FOLLOWUP
from bundle_06344_1339_data import records

def cases():
    for number,profile,label,h,w,lo,hi in records():
        if profile not in ('xp','adena','item') or h not in (9,12) or not 1<=w<=345:
            raise ValueError('Bundle fixture geometry')
        def mask(bits):
            raw=bytes.fromhex(bits)
            if len(raw)!=(h*w+7)//8:raise ValueError('Bundle fixture length')
            return np.unpackbits(np.frombuffer(raw,np.uint8),count=h*w).reshape(h,w).astype(bool)
        low,high=mask(lo),mask(hi)
        if np.any(high & ~low):raise ValueError('Non-nested bundle masks')
        yield number,profile,label if profile=='item' else tuple(label),low,high

def reward_row(profile,low,high):
    h,w=low.shape
    row=np.zeros((h+8,w+8,3),np.uint8)
    for mask,t in ((low,paired.THRESHOLDS[profile][0]),(high,255)):
        row[4:4+h,4:4+w][mask]=(t,0,t) if profile=='xp' else (t,t,0)
    return row

def item_name_details(low,high,alternate):
    """Name suffix only: does not verify a recipient or an acquisition."""
    spans=parts(low,4)
    if not spans or spans!=parts(high,4):return None,'word_bounds',()
    if not all(4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):
        return None,'word_spacing',()
    read=contextual_details if alternate else paired.paired_word_details
    tokens=tuple(read(low[:,a:b],high[:,a:b],'item') for a,b in spans)
    if any(v is None for v,_ in tokens):return None,'unverified_word',tokens
    name=' '.join(v for v,_ in tokens)
    if not name.endswith('.'):return None,'terminal_punctuation',tokens
    return name,'candidate',tokens

def run_bundle_replay():
    cohort=list(cases())
    old=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())
    expanded,_=build_indexes(old)
    targeted,_=build_indexes(old+OBSERVATIONS)
    followup,changes=build_indexes(FOLLOWUP,base=lambda p,t,h:targeted[(p,t,h)] if (p,t,h) in targeted else paired.profile_index(p,t,h))
    original=paired.profile_index
    def evaluate(alternate):
        out=[]
        for source,p,expected,lo,hi in cohort:
            if p=='item':
                value,reason,tokens=item_name_details(lo,hi,alternate)
                reference=dict(enumerate(expected.split()))
            else:
                value,reason,tokens=reward_details(reward_row(p,lo,hi),p,alternate=alternate)
                reference=numeric_reference(p,expected)
            checks=[dict(position=i,outcome=classify(tokens[i][0] if i<len(tokens) else None,label))
                    for i,label in reference.items()]
            out.append(dict(row=source,profile=p,expected=expected,candidate=value,reason=reason,
                            outcome=classify(value,expected),token_checks=checks,
                            token_reasons=[r for _,r in tokens]))
        return out
    def read_with(indexes):
        def lookup(p,t,h):
            return indexes.get((p,t,h)) if (p,t,h) in indexes else original(p,t,h)
        paired._paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=lookup):return evaluate(True)
    try:
        paired._paired_packed.cache_clear()
        base=evaluate(False)
        current=read_with(expanded)
        latest=read_with(targeted)
        recovered=read_with({**targeted,**followup})
    finally:paired._paired_packed.cache_clear()
    keys=[(p,lo.shape,lo.tobytes(),hi.tobytes()) for _,p,_,lo,hi in cohort]
    def summarize(out):
        profiles=defaultdict(Counter);tokens=defaultdict(Counter)
        groups=defaultdict(list)
        for key,detail in zip(keys,out):
            p=detail['profile'];profiles[p][detail['outcome']]+=1
            for c in detail['token_checks']:tokens[p][c['outcome']]+=1
            groups[key].append(detail)
        distinct=defaultdict(Counter)
        for items in groups.values():
            p=items[0]['profile']
            if len({repr(x['expected']) for x in items})!=1:state='conflicting_reference'
            elif len({x['outcome'] for x in items})!=1:state='inconsistent_replay'
            else:state=items[0]['outcome']
            distinct[p][state]+=1
        return dict(source_rows=len(out),distinct_pairs=len(groups),
                    source_outcomes={p:dict(c) for p,c in profiles.items()},
                    distinct_outcomes={p:dict(c) for p,c in distinct.items()},
                    token_outcomes={p:dict(c) for p,c in tokens.items()},details=out)
    return dict(scope='Fresh source cohort, not used for training. Repeated foreground masks and earlier glyph overlaps possible. Reconstructed rewards and isolated item-name suffixes, not full live tracker acceptance.',
                baseline=summarize(base),expanded=summarize(current),targeted=summarize(latest),
                targeted_followup=dict(scope='Post-audit targeted recovery: the fresh failures guided the historical shape search. Not an independent accuracy measurement; strict numeric segmentation unchanged.',
                    observations=len(FOLLOWUP),index_changes=changes,**summarize(recovered)),
                followup_transitions=dict(Counter(a['outcome']+'->'+b['outcome'] for a,b in zip(latest,recovered))))
