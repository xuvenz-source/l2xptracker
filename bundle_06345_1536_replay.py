"""Offline replay of actual shipped strict/expanded reward readers.

Separate the yellow noncurrency control from positive reward outcomes.
Report numeric token abstentions independently of full contextual gates.
No training overlay, monkey-patching, or change to runtime acceptance.
"""
from collections import Counter,defaultdict
import numpy as np
import paired_glyphs as paired
import paired_reward_glyphs as strict
import expanded_reward_shadow as shadow
from bundle_06344_1339_replay import reward_row
from bundle_06345_1536_data import records
from contextual_glyph_replay import numeric_reference,structural_negatives
from historical_glyph_batch2 import classify

def cases():
    for number,profile,label,h,w,lo,hi in records():
        if profile not in ('xp','adena') or h not in (9,12) or not 1<=w<=345:
            raise ValueError('Bundle geometry')
        def unpack(bits):
            raw=bytes.fromhex(bits)
            if len(raw)!=(h*w+7)//8:raise ValueError('Bundle mask length')
            return np.unpackbits(np.frombuffer(raw,np.uint8),count=h*w).reshape(h,w).astype(bool)
        a,b=unpack(lo),unpack(hi)
        if np.any(b & ~a):raise ValueError('Non-nested bundle masks')
        yield number,profile,None if label is None else tuple(label),a,b

def run_bundle_1536():
    cohort=list(cases())
    positives=[(str(n),p,reward_row(p,a,b),label) for n,p,label,a,b in cohort if label is not None]
    negatives=list(structural_negatives(positives))
    def evaluate(reader,number_reader):
        outcomes=defaultdict(Counter);numbers=defaultdict(Counter);details=[]
        for n,p,label,a,b in cohort:
            row=reward_row(p,a,b)
            candidate,reason=reader(row,p)
            outcome=('correct_reject' if candidate is None else 'false_accept') if label is None else classify(candidate,label)
            outcomes[p][outcome]+=1
            tokens=[]
            if label is not None:
                geometry,why=strict._reward_geometry(row,p)
                for i,expected in numeric_reference(p,label).items():
                    if geometry is None:
                        value,token_reason=None,why
                    else:
                        lo,hi,spans=geometry
                        left,right=spans[i]
                        value,token_reason=number_reader(lo[:,left:right],hi[:,left:right],p)
                    result=classify(value,expected)
                    numbers[p][result]+=1
                    tokens.append(dict(position=i,expected=expected,candidate=value,outcome=result,reason=token_reason))
            details.append(dict(row=n,profile=p,expected=label,candidate=candidate,outcome=outcome,reason=reason,number_tokens=tokens))
        rejects=Counter()
        for _,p,_,row in negatives:
            candidate,_=reader(row,p)
            rejects['correct_reject' if candidate is None else 'false_accept']+=1
        return dict(cases=len(details),outcomes={p:dict(c) for p,c in outcomes.items()},
                    numeric_tokens={p:dict(c) for p,c in numbers.items()},details=details,
                    synthetic_controls=dict(cases=len(negatives),outcomes=dict(rejects)))
    paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    try:
        baseline=evaluate(strict.candidate_details,lambda a,b,p:paired.paired_word_details(a,b,p,max_gap=4))
        expanded=evaluate(shadow.candidate_details,lambda a,b,p:shadow.word_details(a,b,p,numeric=True))
    finally:
        paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    return dict(scope='Fresh 0.63.45 reward foreground cohort, not used for training; historical glyph overlap possible. Reconstructed masks and synthetic controls, not live acceptance.',
                source_rows=len(cohort),distinct_pairs=len({(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in cohort}),
                strict=baseline,expanded=expanded)
