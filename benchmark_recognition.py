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

def capture_palette_benchmark(iterations):
    """Compare original and direct foreground union on identical synthetic crops."""
    from chat_style import palette_union,pixel_masks,CUSTOM_COLOURS,DEFAULT_COLOURS
    rng=np.random.default_rng(6329)
    results=[]
    for h,w in ((113,345),(300,600)):
        for label,colours in (('custom',CUSTOM_COLOURS),('default',DEFAULT_COLOURS)):
            targets=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in colours.values()],np.int16)
            rgb=np.clip(targets[rng.integers(0,len(targets),(h,w))]+rng.integers(-60,61,(h,w,3)),0,255).astype(np.uint8)
            args=(rgb,colours,25)
            baseline=lambda rgb,colours,tolerance:np.logical_or.reduce(list(pixel_masks(rgb,colours,tolerance).values()))
            expected=baseline(*args)
            actual=palette_union(*args)
            if not np.array_equal(actual,expected):raise AssertionError('Capture foreground mask parity')
            samples=[[],[]]
            for i in range(3):
                for j,fn in enumerate((baseline,palette_union)):
                    _,elapsed=measure(fn,args,iterations)
                    samples[j].append(elapsed)
            results.append(dict(palette=label,height=h,width=w,baseline_ms=round(float(np.median(samples[0])),4),
                                optimized_ms=round(float(np.median(samples[1])),4),identical=True))
    return results


def capture_overlap_benchmark(iterations):
    """Synthetic exact overlap parity and isolated timing, not game accuracy."""
    from tracker import overlap
    from test_overlap_population_bound import original
    rng=np.random.default_rng(6346)
    results={}
    for name in ('stationary','scroll1','scroll4','unrelated','blank','dense'):
        pairs=[]
        for _ in range(16):
            old=rng.random((16,17,345))<rng.uniform(.001,.3,(16,1,1))
            old[::4]=False
            if name=='stationary':new=old.copy()
            elif name.startswith('scroll'):
                shift=int(name[-1]);new=np.concatenate((old[shift:],old[:shift]))
            elif name=='blank':new=np.zeros_like(old)
            elif name=='dense':new=rng.random(old.shape)<.12
            else:new=rng.random(old.shape)<rng.uniform(.001,.3,(16,1,1))
            if overlap(old,new)!=original(old,new):raise AssertionError('Overlap parity: '+name)
            pairs.append((old,new))
        def batch(fn):
            for old,new in pairs:fn(old,new)
        times=[[],[]]
        for repeat in range(3):
            for mode in ((0,1) if repeat%2==0 else (1,0)):
                _,ms=measure(batch,((original,overlap)[mode],),iterations)
                times[mode].append(ms/len(pairs))
        results[name]=dict(cases=len(pairs),identical=True,
                           original_ms_per_frame=round(float(np.median(times[0])),5),
                           optimized_ms_per_frame=round(float(np.median(times[1])),5))
    return dict(scope='Synthetic 16-row 17x345 binary masks; isolated overlap wall time, excludes capture, OCR and tracker UI.',scenarios=results)


def legacy_colour_benchmark(iterations):
    """Isolated one-colour OCR preparation, synthetic data, pixel parity."""
    from tracker import colour_mask_for,LEGACY_COLOUR_KINDS
    rng=np.random.default_rng(6346)
    rows=[rng.integers(0,256,(17,345,3),dtype=np.uint8) for _ in range(32)]
    thresholds=((140,75),(115,60),(165,95),(110,72),(170,110))
    cases=[(row,t,c) for row in rows for t,c in thresholds]
    def original(rgb,t,c):
        r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
        return {'xp':(np.minimum(r,b)>t)&(np.minimum(r,b)-g>c),
                'adena':(np.minimum(r,g)>t)&(np.minimum(r,g)-b>c),
                'item':(g>t)&(g-np.maximum(r,b)>c),
                'consumable':(b>t)&(g>t-50)&(np.minimum(g,b)-r>c)&(b-g>15)}
    results={}
    for kind in LEGACY_COLOUR_KINDS:
        for row,t,c in cases:
            if not np.array_equal(original(row,t,c)[kind],colour_mask_for(row,kind,t,c)):
                raise AssertionError('Legacy mask parity')
        def batch(old):
            for row,t,c in cases:
                if old:original(row,t,c)[kind]
                else:colour_mask_for(row,kind,t,c)
        times=[[],[]]
        for repeat in range(3):
            for mode in ((0,1) if repeat%2==0 else (1,0)):
                _,ms=measure(batch,(mode==0,),iterations)
                times[mode].append(ms/len(cases))
        results[kind]=dict(cases=len(cases),identical=True,
                           original_ms_per_mask=round(float(np.median(times[0])),5),
                           isolated_ms_per_mask=round(float(np.median(times[1])),5))
    return dict(scope='Synthetic 17x345 RGB masks; isolated wall time, excludes capture, Tesseract and tracker processing.',profiles=results)


def column_span_benchmark(iterations):
    """Original versus direct occupied-column segmentation, synthetic only."""
    from chat_native import parts
    rng=np.random.default_rng(6346)
    masks=[]
    for _ in range(64):
        mask=np.zeros((12,345),bool);cursor=3
        while cursor<330:
            width=int(rng.integers(2,9))
            mask[:,cursor:cursor+width]=rng.random((12,width))<.45
            cursor+=width+int(rng.integers(1,8))
        masks.append(mask)
    def original(mask,gap):
        xs=np.flatnonzero(mask.any(0))
        return [(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1) if len(g)]
    results=[]
    for gap in (1,4,5):
        def batch(fn):return [fn(mask,gap) for mask in masks]
        if batch(original)!=batch(parts):raise AssertionError('Column span decision parity')
        times=[[],[]]
        for i in range(5):
            for j in ((0,1) if i%2==0 else (1,0)):
                _,elapsed=measure(batch,((original,parts)[j],),iterations)
                times[j].append(elapsed/len(masks))
        results.append(dict(gap=gap,masks=len(masks),identical=True,
                            original_ms=round(float(np.median(times[0])),5),
                            direct_ms=round(float(np.median(times[1])),5)))
    return dict(scope='Synthetic clustered foreground masks; isolated segmentation wall time, not whole-app CPU.',results=results)


def packed_recognition_benchmark():
    """Same-run cold digit scoring and glyph-index construction parity."""
    from numeric_templates import classify_array,classify_digit,digit_index,library
    from chat_glyphs import inventory
    from glyph_core import add_variants
    rng=np.random.default_rng(6332)
    glyphs=[]
    for templates in library()['digits'].values():
        for mask in templates:
            glyphs.append(mask)
            changed=mask.copy()
            changed.flat[int(rng.integers(mask.size))]^=True
            glyphs.append(changed)
    args=[(*mask.shape,np.packbits(mask).tobytes(),True) for mask in glyphs]
    assert digit_index() is not None
    expected=[classify_array(mask,True) for mask in glyphs]
    assert [classify_digit(*a) for a in args]==expected
    def original_digits():
        return [classify_array(mask,True) for mask in glyphs]
    def packed_digits():
        classify_digit.cache_clear()
        return [classify_digit(*a) for a in args]
    labels=[labels for thresholds in inventory().values() for labels in thresholds.values()]
    def original_index():
        index={}
        for group in labels:
            for label,variants in group.items():
                for h,w,raw in variants:
                    if h>12:continue
                    mask=np.unpackbits(np.frombuffer(bytes.fromhex(raw),np.uint8),count=h*w).reshape(h,w)
                    key=np.packbits(np.pad(mask,((0,12-h),(0,0)))).tobytes()
                    index.setdefault(w,{}).setdefault(key,set()).add(label)
        return index
    def packed_index():
        index={}
        for group in labels:add_variants(index,group,12)
        return index
    results=[]
    for name,baseline,optimized,units in (
            ('digit_scoring',original_digits,packed_digits,len(args)),
            ('glyph_index',original_index,packed_index,1)):
        assert baseline()==optimized()
        times=[[],[]]
        for i in range(5):
            for j in ((0,1) if i%2==0 else (1,0)):
                start=time.perf_counter()
                (baseline,optimized)[j]()
                times[j].append((time.perf_counter()-start)*1000/units)
        results.append(dict(operation=name,units=units,baseline_ms=round(float(np.median(times[0])),5),
                            optimized_ms=round(float(np.median(times[1])),5),identical=True))
    return results


def exact_witness_gate_benchmark(iterations):
    """Compare paired recognition with and without the low-digest rejection gate."""
    from unittest.mock import patch
    from test_verified_rewards_06330 import rows
    from verified_rewards_06330 import recognise
    class AllWitnesses:
        def __contains__(self,key):return True
    known=[];negative=[]
    for kind,_,row in rows():
        known.append((row,kind))
        changed=row.copy()
        pixels=np.argwhere(changed[:,:,0]==255)
        y,x=pixels[len(pixels)//2]
        changed[y,x]=0
        negative.append((changed,kind))
    results={}
    for label,cases in (('verified',known),('altered',negative)):
        def batch():return [recognise(*args) for args in cases]
        baseline=[];optimized=[]
        with patch('verified_rewards_06330.LOW_WITNESSES',AllWitnesses()):
            expected=batch()
        actual=batch()
        if actual!=expected:raise AssertionError('Exact witness gate decision parity failed')
        for _ in range(3):
            with patch('verified_rewards_06330.LOW_WITNESSES',AllWitnesses()):
                _,elapsed=measure(batch,(),iterations)
            baseline.append(elapsed/len(cases))
            _,elapsed=measure(batch,(),iterations)
            optimized.append(elapsed/len(cases))
        results[label]=dict(cases=len(cases),identical=True,baseline_ms=round(float(np.median(baseline)),5),
                            optimized_ms=round(float(np.median(optimized)),5))
    return results


def reward_token_replay(cases):
    """Position-specific gaps; a rejected geometry is not a token failure."""
    from paired_reward_glyphs import audit_reward_tokens
    profiles={}
    for row,kind,expected in cases:
        group=profiles.setdefault(kind,dict(rows=0,layout_eligible=0,
                                            geometry_reasons=Counter(),positions={}))
        group['rows']+=1
        tokens,reason=audit_reward_tokens(row,kind)
        group['geometry_reasons'][reason]+=1
        if tokens is None:continue
        if len(tokens)!=len(expected):raise AssertionError('Reference token count mismatch')
        group['layout_eligible']+=1
        for i,((actual,reason),reference) in enumerate(zip(tokens,expected)):
            stats=group['positions'].setdefault(str(i),dict(outcomes=Counter(),reasons=Counter()))
            if actual is None:outcome='abstain'
            elif isinstance(reference,tuple):outcome='correct' if actual in reference else 'wrong'
            else:outcome='correct' if actual==reference else 'wrong'
            stats['outcomes'][outcome]+=1
            stats['reasons'][reason]+=1
    return profiles


def captured_reward_token_replay():
    """Keep historical and newest reconstructed foreground cohorts separate."""
    import base64,zlib
    from test_small_xp_spacing import rows as xp_rows
    from test_small_reward_reliability import rows as reward_rows
    from test_verified_rewards_06330 import rows as verified_rows
    from test_bundle_06344 import SAMPLES
    def xp_reference(xp,sp):
        return ('You','have','acquired',str(xp),'XP','and',str(sp),'SP.')
    def adena_reference(value):
        # Older fixtures label the amount, not the exact verb.
        return ('You','have',('earned','obtained'),str(value),'Adena.')
    historical=[(row,'xp',xp_reference(292,11)) for _,row in xp_rows()]
    historical.extend((row,'adena',adena_reference(value))
                      for _,value,row in reward_rows() if value!='shot')
    verified=[]
    for kind,event,row in verified_rows():
        if event[0]=='xp':verified.append((row,kind,xp_reference(event[3],event[4])))
        elif event[0]=='adena':verified.append((row,kind,adena_reference(event[3])))
    latest=[]
    for kind,h,w,top,left,line,pair in SAMPLES:
        if kind!='adena':continue
        row=np.zeros((17,345,3),np.uint8)
        for packed,t in zip(pair,(180,255)):
            bits=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),
                               count=h*w).reshape(h,w).astype(bool)
            row[top:top+h,left:left+w][bits]=(t,t,0)
        latest.append((row,kind,tuple(line.split())))
    return dict(scope='Offline token comparisons after exact shared row geometry; positions are zero-based. '
                      'All eligible tokens are evaluated even after an earlier abstention. '
                      'Historical amount-only labels allow either Adena verb. '
                      'Reconstructed fixtures overlap training evidence and are not held-out accuracy.',
                small_06311=reward_token_replay(historical),
                witnesses_06330=reward_token_replay(verified),
                witnesses_06344=reward_token_replay(latest))


def expanded_shadow_benchmark(iterations):
    """Compare real shadow paths on reconstructed rows, not capture/OCR."""
    from historical_glyph_batch2 import reward_cases
    from historical_glyph_replay import validation_rows
    from paired_reward_glyphs import candidate_details as strict
    from paired_glyphs import _paired_packed,THRESHOLDS
    import expanded_reward_shadow as expanded
    rows=[(row,profile,expected) for _,profile,row,expected in
          (*tuple(reward_cases()),*tuple(validation_rows()))]
    readers=(('strict',strict,_paired_packed),('expanded',expanded.candidate_details,expanded._shadow_word))
    results={}
    def execute(reader):
        return [reader(row,profile) for row,profile,_ in rows]
    def time_batch(reader,repetitions):
        cpu=time.thread_time();wall=time.perf_counter()
        for _ in range(repetitions):actual=execute(reader)
        return actual,(time.perf_counter()-wall)*1000/(len(rows)*repetitions),(time.thread_time()-cpu)*1000/(len(rows)*repetitions)
    try:
        # Initial index/data construction is reported separately. These
        # are process-local timings in this offline benchmark only.
        expanded._training.cache_clear()
        expanded.expanded_index.cache_clear()
        started=time.perf_counter()
        for profile in ('xp','adena'):
            for h in (9,12):
                for threshold in THRESHOLDS[profile]:
                    expanded.expanded_index(profile,threshold,h)
        init_ms=(time.perf_counter()-started)*1000
        for name,reader,cache in readers:
            expected=execute(reader)
            results[name]=dict(cases=len(rows),outcomes=dict(Counter(classify(value,label)
                    for (value,_),(_,_,label) in zip(expected,rows))),timings={})
            times={'cold':[],'warm':[]}
            for _ in range(3):
                cache.cache_clear()
                actual,wall,cpu=time_batch(reader,1)
                if actual!=expected:raise AssertionError('Cold shadow decision changed')
                times['cold'].append((wall,cpu))
                actual,wall,cpu=time_batch(reader,iterations)
                if actual!=expected:raise AssertionError('Warm shadow decision changed')
                times['warm'].append((wall,cpu))
            for temperature,values in times.items():
                results[name]['timings'][temperature]=dict(
                    median_wall_ms_per_row=round(float(np.median([v[0] for v in values])),5),
                    median_thread_cpu_ms_per_row=round(float(np.median([v[1] for v in values])),5))
            info=cache.cache_info()
            results[name]['cache']=dict(entries=info.currsize,capacity=info.maxsize,hits=info.hits,misses=info.misses)
    finally:
        _paired_packed.cache_clear()
        expanded._shadow_word.cache_clear()
    return dict(scope='Offline reconstructed historical rows; cold word cache, warm indexes. Repeated words may be reused within a cold batch. Index construction includes training decode and any missing base indexes. No gameplay CPU or accuracy estimate.',
                expanded_index_initialization_wall_ms=round(init_ms,5),**results)


def glyph_composition_replay(iterations):
    """Separate captured words, known character observations and synthetic amounts."""
    from historical_glyph_replay import run_historical_overlay
    from historical_glyph_batch2 import run_batch2
    from contextual_glyph_replay import run_context_replay
    from glyph_gap_audit import run_gap_audit
    from targeted_glyph_replay import run_targeted_replay
    from independent_stack_replay import run_stack_replay
    from bundle_06344_1339_replay import run_bundle_replay
    from bundle_gap_audit import run_fresh_gap_audit
    from bundle_06345_1536_replay import run_bundle_1536
    from snapshot_06345_1621_loot_replay import run_snapshot_loot
    from bundle_06345_1633_replay import run_final_bundle
    from paired_glyphs import paired_word_details,_paired_packed
    from chat_glyphs import decode_word_pair,reward_candidate
    from paired_reward_glyphs import candidate_details
    from chat_glyph_data import GLYPHS_06344,GLYPHS_06344_EXTENDED
    from test_chat_glyphs import FIXTURES,mask
    from test_paired_reward_glyphs import synthetic_adena
    from test_small_xp_spacing import rows as xp_rows
    from test_small_reward_reliability import rows as reward_rows
    observations=[]
    seen=set()
    for _,profile,label,h,w,lo,hi in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED):
        key=(profile,label,h,w,lo,hi)
        if key in seen:continue
        seen.add(key)
        observations.append((profile,label,mask(lo,h,w),mask(hi,h,w)))
    captured=[(profile,label,mask(lo,h,w),mask(hi,h,w))
              for profile,label,h,w,lo,hi in FIXTURES]
    groups={}
    for name,cases in (('observed_characters',observations),('captured_words',captured)):
        counts={};reasons=Counter()
        def batch():
            return [paired_word_details(lo,hi,profile) for profile,_,lo,hi in cases]
        _paired_packed.cache_clear()
        expected=batch()
        for (profile,label,lo,hi),(result,reason) in zip(cases,expected):
            group=counts.setdefault(profile,{'pooled':Counter(),'paired':Counter()})
            group['pooled'][classify(decode_word_pair(lo,hi),label)]+=1
            group['paired'][classify(result,label)]+=1
            reasons[reason]+=1
        cold=[];warm=[]
        for _ in range(3):
            _paired_packed.cache_clear()
            start=time.perf_counter()
            actual=batch()
            cold.append((time.perf_counter()-start)*1000/len(cases))
            if actual!=expected:raise AssertionError('Cold paired glyph decision changed')
            actual,ms=measure(batch,(),iterations)
            warm.append(ms/len(cases))
            if actual!=expected:raise AssertionError('Warm paired glyph decision changed')
        groups[name]=dict(cases=len(cases),profiles={p:{k:dict(v) for k,v in g.items()} for p,g in counts.items()},
                          reasons=dict(reasons),cold_batch_median_ms_per_word=round(float(np.median(cold)),5),
                          warm_median_ms_per_word=round(float(np.median(warm)),5))
    real=[(row,'xp',(292,11)) for _,row in xp_rows()]
    real.extend((row,'adena',(value,)) for _,value,row in reward_rows() if value!='shot')
    synthetic=[(synthetic_adena(str(value)),'adena',(value,)) for value in (7,123,9081726,54321)]
    synthetic.extend((synthetic_adena(text),'adena',None) for text in ('0','01','12345678'))
    for name,cases in (('captured_rewards',real),('synthetic_rewards',synthetic)):
        counts={'pooled':Counter(),'paired':Counter()};reasons=Counter()
        for row,kind,expected in cases:
            result,reason=candidate_details(row,kind)
            counts['pooled'][classify(reward_candidate(row,kind),expected)]+=1
            counts['paired'][classify(result,expected)]+=1
            reasons[reason]+=1
        groups[name]=dict(cases=len(cases),outcomes={k:dict(v) for k,v in counts.items()},paired_reasons=dict(reasons))
    _paired_packed.cache_clear()
    return dict(scope='Known corpus character observations, overlapping captured replay fixtures and separately reported synthetic recombinations. Not held-out gameplay accuracy. Timing excludes capture, OCR and tracker UI; cold batch may reuse duplicate keys within a batch. Comparison only.',token_audit=captured_reward_token_replay(),historical_overlay=run_historical_overlay(),historical_batch2=run_batch2(),contextual_replay=run_context_replay(),expanded_shadow_benchmark=expanded_shadow_benchmark(iterations),glyph_gap_audit=run_gap_audit(),targeted_glyph_replay=run_targeted_replay(),independent_stack_replay=run_stack_replay(),bundle_06344_1339=run_bundle_replay(),bundle_gap_audit=run_fresh_gap_audit(),bundle_gap_followup=run_fresh_gap_audit(followup=True),bundle_06345_1536=run_bundle_1536(),snapshot_06345_1621_loot=run_snapshot_loot(),bundle_06345_1633=run_final_bundle(),**groups)


def native_threshold_benchmark(iterations,*,row_count=256,repeats=5):
    """Direct-vs-shared masks on identical synthetic RGB, alternating order."""
    from chat_native import colour_mask,reward_mask_reader
    rng=np.random.default_rng(6355)
    rows=rng.integers(0,256,(row_count,19,345,3),dtype=np.uint8)
    results=[]
    for kind,thresholds in (
            ('xp',(235,245)),('adena',(180,195)),('shot',(230,250)),
            ('xp',(176,181,235,245)),('adena',(176,180,181,195)),
            ('shot',(230,235,245,250,255))):
        def original(row):
            cache={}
            def read(t):
                if t not in cache:cache[t]=colour_mask(row,kind,t)
                return cache[t]
            return read
        def current(row):return reward_mask_reader(row,kind)
        def batch(factory):
            for row in rows:
                reader=factory(row)
                for t in thresholds:reader(t)
        for row in rows:
            a,b=original(row),current(row)
            for t in thresholds:
                if not np.array_equal(a(t),b(t)):raise AssertionError('Native threshold parity')
        times=[[],[]]
        for i in range(repeats):
            for mode in ((0,1) if i%2==0 else (1,0)):
                started=time.perf_counter()
                for _ in range(iterations):batch((original,current)[mode])
                times[mode].append((time.perf_counter()-started)*1000/iterations)
        results.append(dict(profile=kind,thresholds=list(thresholds),rows=row_count,
            identical=True,baseline_batch_ms=round(float(np.median(times[0])),5),
            optimized_batch_ms=round(float(np.median(times[1])),5)))
    return dict(scope='Synthetic uint8 RGB, fresh row-local reader per row, exact same threshold requests; alternating median wall time. Excludes capture, glyph decoding and OCR. No timing assertion.',
                results=results)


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
    from chat_glyphs import inventory_summary
    from paired_glyphs import geometry_coverage_summary
    return dict(version=VERSION,channel=BUILD_CHANNEL,generated_digit_counts=fonts,glyph_coverage=glyphs,
                shared_glyph_inventory=inventory_summary(),paired_glyph_geometry=geometry_coverage_summary(),
                notes=__doc__.strip(),vitals=replay(vital,recognise_vital_pair,vital_candidate,iterations),
                chat=replay(chat,recognise,chat_candidate,iterations),small_rewards=small_reward_replay(iterations),capture_palette=capture_palette_benchmark(iterations),column_spans=column_span_benchmark(iterations),legacy_colour_masks=legacy_colour_benchmark(iterations),capture_overlap=capture_overlap_benchmark(iterations),packed_recognition=packed_recognition_benchmark(),native_threshold_masks=native_threshold_benchmark(iterations),exact_witness_gate=exact_witness_gate_benchmark(iterations),glyph_composition=glyph_composition_replay(iterations))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);p.add_argument('--iterations',type=int,default=10);a=p.parse_args()
    if not 1<=a.iterations<=100:p.error('iterations must be 1–100')
    result=run(a.iterations);text=json.dumps(result,indent=2)
    print(text)
    if a.output:a.output.write_text(text+'\n',encoding='utf-8')
    return 0

if __name__=='__main__':raise SystemExit(main())
