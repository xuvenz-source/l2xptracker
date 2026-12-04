"""Offline historical glyph overlay experiment. Never imported by tracker."""
import base64,zlib
from collections import Counter
from unittest.mock import patch
import numpy as np
from glyph_core import add_variants
from paired_glyphs import profile_index,_paired_packed,THRESHOLDS
from paired_reward_glyphs import candidate_details,audit_reward_tokens
from historical_glyph_evidence import OBSERVATIONS,VALIDATION

def overlay_indexes():
    """Copy base indexes and retain every competing label, never overwrite."""
    indexes={};stats={}
    for h in (9,12):
        for t,j in zip(THRESHOLDS['xp'],(4,5)):
            original=profile_index('xp',t,h)
            index={w:{key:set(labels) for key,labels in bucket.items()} for w,bucket in original.items()}
            for rec in OBSERVATIONS:
                _,label,gh,w,_,_=rec
                add_variants(index,{label:((gh,w,rec[j]),)},h)
            indexes[('xp',t,h)]=index
            before=sum(len(labels)>1 for bucket in original.values() for labels in bucket.values())
            after=sum(len(labels)>1 for bucket in index.values() for labels in bucket.values())
            stats[f'{h}:{t}']=dict(new_shapes=sum(map(len,index.values()))-sum(map(len,original.values())),
                                   ambiguous_before=before,ambiguous_after=after)
    return indexes,stats

def validation_rows():
    for name,profile,y,x,h,w,expected,packed in VALIDATION:
        raw=zlib.decompress(base64.b64decode(packed));size=(h*w+7)//8
        if len(raw)!=2*size:raise ValueError('Invalid paired fixture')
        row=np.zeros((17,345,3),np.uint8)
        for offset,t in zip((0,size),(THRESHOLDS[profile][0],255)):
            bits=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][bits]=(t,0,t) if profile=='xp' else (t,t,0)
        yield name,profile,row,expected

def run_historical_overlay():
    """Measure baseline and isolated XP overlay on the later validation rows.

    Only run offline in a single-threaded benchmark; patched indexes and
    cache clearing must never run in a tracker process.
    """
    from benchmark_recognition import classify
    indexes,stats=overlay_indexes()
    cases=list(validation_rows())
    def evaluate():
        report={}
        for name,profile,row,expected in cases:
            value,reason=candidate_details(row,profile)
            tokens,geometry=audit_reward_tokens(row,profile)
            report[name]=dict(profile=profile,expected=expected,candidate=value,
                              outcome=classify(value,expected),reason=reason,geometry=geometry,
                              token_reasons=None if tokens is None else [reason for _,reason in tokens])
        return report
    def alternate(profile,t,h):
        key=(profile,t,h)
        return indexes[key] if key in indexes else profile_index(*key)
    _paired_packed.cache_clear()
    try:
        baseline=evaluate()
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=alternate):
            expanded=evaluate()
    finally:
        _paired_packed.cache_clear()
    return dict(scope='Visually labelled historical XP glyphs, offline overlay only. Later rows were not used for this overlay; glyph shapes and previous repository fixtures may overlap. Not gameplay accuracy.',
                observations=len(OBSERVATIONS),index_changes=stats,validation_rows=len(cases),
                baseline_outcomes=dict(Counter(r['outcome'] for r in baseline.values())),
                overlay_outcomes=dict(Counter(r['outcome'] for r in expanded.values())),
                baseline=baseline,overlay=expanded)
