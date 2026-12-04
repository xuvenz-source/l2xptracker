"""Offline four-profile archive overlay and reserved-recording replay.

Never imported by the live tracker. All experiments run sequentially;
cached word decisions are cleared when switching exact indexes.
"""
from collections import Counter,defaultdict
import base64
import zlib
from unittest.mock import patch
import numpy as np
from glyph_core import add_variants
from paired_glyphs import THRESHOLDS,profile_index,paired_word_details,_paired_packed
from paired_reward_glyphs import candidate_details,audit_reward_tokens
from historical_glyph_batch2_data import observations,decode,REWARD_VALIDATION,WORD_VALIDATION
from historical_glyph_evidence import OBSERVATIONS as EARLIER_XP


def unpack(h,w,bits):
    if h not in (9,12) or not 1<=w<=128:raise ValueError('Invalid word geometry')
    raw=bytes.fromhex(bits)
    if len(raw)!=(h*w+7)//8:raise ValueError('Invalid packed glyph length')
    return np.unpackbits(np.frombuffer(raw,np.uint8),count=h*w).reshape(h,w).astype(bool)


def build_indexes(entries,base=profile_index):
    """Copy only affected profile indexes; preserve competing labels."""
    grouped=defaultdict(list)
    for source,profile,label,h,w,lo,hi in entries:
        grouped[profile].append((label,h,w,lo,hi))
    indexes={};stats={}
    for profile,records in grouped.items():
        for h in (9,12):
            for t,j in zip(THRESHOLDS[profile],(3,4)):
                original=base(profile,t,h)
                index={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in original.items()}
                for label,gh,w,lo,hi in records:
                    bits=(lo,hi)[j-3]
                    add_variants(index,{label:((gh,w,bits),)},h)
                key=(profile,t,h)
                indexes[key]=index
                old_count=sum(len(bucket) for bucket in original.values())
                new_count=sum(len(bucket) for bucket in index.values())
                added_conflicts=sum(len(labels)>1 and len(original.get(w,{}).get(bits,()))<=1
                                     for w,bucket in index.items() for bits,labels in bucket.items())
                stats[f'{profile}:{t}:{h}']=dict(new_shapes=new_count-old_count,
                    new_ambiguous_shapes=added_conflicts,
                    ambiguous_before=sum(len(labels)>1 for bucket in original.values() for labels in bucket.values()),
                    ambiguous_after=sum(len(labels)>1 for bucket in index.values() for labels in bucket.values()))
    return indexes,stats


def reward_cases():
    for source,profile,h,w,expected,packed in decode(REWARD_VALIDATION):
        raw=zlib.decompress(base64.b64decode(packed,validate=True))
        size=(h*w+7)//8
        if len(raw)!=2*size:raise ValueError('Invalid reward fixture length')
        # Translate only into a blank padded row. Preserve foreground geometry.
        row=np.zeros((h+8,w+8,3),np.uint8)
        for offset,t in zip((0,size),(THRESHOLDS[profile][0],255)):
            mask=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[4:4+h,4:4+w][mask]=(t,0,t) if profile=='xp' else (t,t,0)
        yield source,profile,row,tuple(expected)


def word_cases():
    for source,profile,label,h,w,lo,hi in decode(WORD_VALIDATION):
        yield source,profile,label,unpack(h,w,lo),unpack(h,w,hi)


def classify(value,expected):
    return 'abstain' if value is None else 'correct' if value==expected else 'wrong'


def run_batch2():
    entries=tuple(observations())
    previous=tuple((source,'xp',label,h,w,lo,hi) for source,label,h,w,lo,hi in EARLIER_XP)
    batch_indexes,batch_stats=build_indexes(entries)
    combined_indexes,combined_stats=build_indexes(previous+entries)
    observed=[(source,profile,label,unpack(h,w,lo),unpack(h,w,hi)) for source,profile,label,h,w,lo,hi in entries]
    words=list(word_cases())
    rewards=list(reward_cases())
    def evaluate():
        results={}
        for group,cases in (('observed_glyphs',observed),('reserved_words',words)):
            details=[]
            for source,profile,expected,low,high in cases:
                value,reason=paired_word_details(low,high,profile)
                details.append(dict(source=source,profile=profile,expected=expected,candidate=value,
                                    outcome=classify(value,expected),reason=reason))
            results[group]=details
        details=[]
        for source,profile,row,expected in rewards:
            value,reason=candidate_details(row,profile)
            tokens,geometry=audit_reward_tokens(row,profile)
            details.append(dict(source=source,profile=profile,expected=expected,candidate=value,
                                outcome=classify(value,expected),reason=reason,geometry=geometry,
                                token_reasons=None if tokens is None else [r for _,r in tokens]))
        results['reserved_rewards']=details
        return results
    def read_with(indexes):
        def select(profile,t,h):
            key=(profile,t,h)
            return indexes[key] if key in indexes else profile_index(*key)
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=select):
            return evaluate()
    _paired_packed.cache_clear()
    try:
        baseline=evaluate()
        batch=read_with(batch_indexes)
        combined=read_with(combined_indexes)
    finally:
        _paired_packed.cache_clear()
    def summarize(results):
        report={}
        for group,rows in results.items():
            by_profile=defaultdict(Counter)
            for row in rows:by_profile[row['profile']][row['outcome']]+=1
            report[group]={'cases':len(rows),'profiles':{p:dict(c) for p,c in by_profile.items()}}
        return report
    def transitions(result):
        return {group:dict(Counter(a['outcome']+'->'+b['outcome']
                     for a,b in zip(baseline[group],rows))) for group,rows in result.items()}
    return dict(scope='Offline exact profile-paired comparison only. Observed glyphs are training replay. Reserved words and rewards use later source rows excluded from this batch; earlier repository evidence and individual character shapes may overlap. Translated foreground masks are not full screenshots or held-out gameplay accuracy.',
                observations=dict(Counter(x[1] for x in entries)),
                source_rows=len(set(x[0] for x in entries)),index_changes=batch_stats,
                combined_index_changes=combined_stats,
                baseline=summarize(baseline),batch=summarize(batch),combined=summarize(combined),
                batch_transitions=transitions(batch),combined_transitions=transitions(combined),
                reserved_details={name:{g:rows for g,rows in report.items() if g!='observed_glyphs'}
                    for name,report in (('baseline',baseline),('batch',batch),('combined',combined))})
