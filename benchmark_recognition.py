"""Offline replay of existing game pixel fixtures. No game access or uploads.

The vital fixtures overlap the verified library. Chat fixtures are labelled
held-out rows, but the vocabulary overlaps. Neither is a gameplay accuracy
estimate. Timings are local CPU timings, excluding capture and OCR.
"""
import argparse,json,sys,time
from pathlib import Path
from collections import Counter
import numpy as np
from version import VERSION,BUILD_CHANNEL
from experimental_tahoma import candidates,chat_candidate,vital_candidate,coverage,known_shapes,PROFILES
from vital_digits import recognise_vital_pair
from chat_native import recognise

UNLABELLED=object()

def classify(actual,expected):
    if expected is UNLABELLED:return 'unlabelled_abstain' if actual is None else 'unlabelled_candidate'
    if actual is None:return 'abstain' if expected is not None else 'correct_reject'
    if expected is None:return 'false_accept'
    return 'correct' if actual==expected else 'wrong'

def measure(fn,args,iterations):
    start=time.perf_counter()
    for _ in range(iterations):result=fn(*args)
    return result,(time.perf_counter()-start)*1000/iterations

def replay(fixtures,baseline,experimental,iterations):
    counts={k:Counter() for k in ('baseline','candidate','combined')};timing={k:[] for k in ('baseline','candidate')}
    comparisons=Counter()
    for args,expected in fixtures:
        a,ms=measure(baseline,args,iterations);timing['baseline'].append(ms)
        b,ms=measure(experimental,args,iterations);timing['candidate'].append(ms)
        for k,v in (('baseline',a),('candidate',b),('combined',a if a is not None else b)):
            counts[k][classify(v,expected)]+=1
        if a is None and b is not None:counts['combined']['new_candidate']+=1
        if a is None and b is None:comparisons['both_abstain']+=1
        elif a is None:comparisons['candidate_only']+=1
        elif b is None:comparisons['baseline_only']+=1
        elif a==b:comparisons['agree']+=1
        else:comparisons['conflict']+=1
    return dict(cases=len(fixtures),outcomes={k:dict(v) for k,v in counts.items()},
                comparisons=dict(comparisons),
                median_ms={k:round(float(np.median(v)),4) if v else None for k,v in timing.items()})

def small_reward_replay(iterations):
    """Training replays and one deliberately altered word; not held-out accuracy."""
    from small_reward import recognise as small
    from test_small_xp_spacing import rows as xp_rows
    from test_small_reward_reliability import rows as reward_rows
    from test_small_word_glyphs_06312 import rows as latest_rows
    from test_paired_reward_words import variant
    fixtures=[((row,'xp'),(292,11)) for _,row in xp_rows()]
    fixtures.extend(((row,'xp'),(292,11)) for _,kind,row in latest_rows() if kind=='xp')
    fixtures.extend(((row,'adena'),(value,)) for _,value,row in reward_rows() if value!='shot')
    row,_=variant()
    fixtures.append(((row,'xp'),(292,11)))
    fixtures.extend([((np.zeros_like(row),'xp'),None),((row[:,26:],'xp'),None)])
    out=replay(fixtures,lambda row,kind:small(row,kind,allow_paired=False),small,iterations)
    out['scope']='Strict-only versus paired fixed-word path on identical labelled replay masks; CPU timing excludes OCR, capture and UI.'
    return out

def run(iterations=10):
    sys.path.insert(0,str(Path(__file__).parent/'tests'))
    from test_vital_digits import sample,SAMPLES
    from test_chat_native import samples
    fonts={p:len(candidates(p)) for p in PROFILES}
    glyphs={p:coverage(p,candidates(p),known_shapes(p)) for p in PROFILES}
    vital=[];chat=[]
    seen=set()
    for i in range(len(SAMPLES)):
        expected,fraction,rgb=sample(i)
        if rgb.tobytes() in seen:continue
        seen.add(rgb.tobytes())
        vital.extend([((rgb,fraction),expected),((np.zeros_like(rgb),fraction),None),((rgb,1. if fraction<.5 else .1),None)])
    for size,kind,text,expected,row in samples():
        if kind not in ('xp','adena'):continue
        # A fixture that the original native decoder could not recognise is
        # not necessarily a negative reward. Keep those outcomes unlabelled.
        chat.append(((row,kind),expected if expected is not None else UNLABELLED))
        if expected is not None:
            chat.extend([((np.zeros_like(row),kind),None),((row[:,4:],kind),None)])
    return dict(version=VERSION,channel=BUILD_CHANNEL,generated_digit_counts=fonts,glyph_coverage=glyphs,
                notes=__doc__.strip(),vitals=replay(vital,recognise_vital_pair,vital_candidate,iterations),
                chat=replay(chat,recognise,chat_candidate,iterations),small_rewards=small_reward_replay(iterations))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);p.add_argument('--iterations',type=int,default=10);a=p.parse_args()
    if not 1<=a.iterations<=100:p.error('iterations must be 1–100')
    result=run(a.iterations);text=json.dumps(result,indent=2)
    print(text)
    if a.output:a.output.write_text(text+'\n',encoding='utf-8')
    return 0

if __name__=='__main__':raise SystemExit(main())
