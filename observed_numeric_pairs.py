"""Offline exact observed-pair numeric field reader.

Shares the glyph segmentation engine and historical numeric conflict
indexes. A native comma is a real glyph, not discarded unknown ink.
A field candidate is not a complete reward or live authority.
"""
import re
from functools import lru_cache
import numpy as np
from glyph_core import add_variants
from immutable_glyph_index import frozen_index
from observed_glyph_pairs import build_pair_index
from observed_numeric_data_06356 import NUMERIC_RECORDS,NUMERIC_TEMPORAL
from observed_numeric_data_06357 import ADENA_PAIRS,ADENA_REVIEWED
from paired_glyphs import THRESHOLDS,profile_index,decode_observed_masks

FIELDS={'xp':('xp',12),'sp':('xp',9),'adena':('adena',9)}

def legacy_numeric_index(profile,threshold,height):
    """Normalize only real nine-row digit shapes; preserve every label."""
    if profile=='xp':
        from xp_exact17 import digits
        table=digits(threshold)
    else:
        from small_reward import small_adena_library
        table={}
        for d in '0123456789':
            for sig in small_adena_library(threshold).get('d:'+d,()):
                table.setdefault(sig,set()).add(d)
    records={}
    for (shape,bits),labels in table.items():
        h,w=map(int,shape.split('x'))
        if h!=9 or not 1<=w<=70:continue
        raw=bits.to_bytes((h*w+7)//8,'big').hex()
        for label in labels:records.setdefault(label,[]).append((h,w,raw))
    index={}
    add_variants(index,records,height)
    return index

# 04:21 bundle rows 21/22: separately reviewed pairs. Keep rows
# 24/32 reserved, including their previously unseen 2/6 variants.
FOLLOWUP_ADENA=(
    ('7',9,6,'fc108210c21840','fc108210421840'),
    ('3',9,5,'f042618423f0','f042618423f0'),
    ('2',9,5,'7042111998f8','7042111998f8'),
    ('0',9,5,'74a318c63370','74a318c63270'),
)

@lru_cache(maxsize=15)
def numeric_index(field,temporal,latest=False,reviewed=False,followup=False):
    profile,height=FIELDS[field]
    records=NUMERIC_RECORDS[profile]
    if temporal or latest or reviewed or followup:records=(*records,*NUMERIC_TEMPORAL[profile])
    if (latest or reviewed or followup) and profile=='adena':records=(*records,*ADENA_PAIRS)
    if (reviewed or followup) and profile=='adena':records=(*records,*ADENA_REVIEWED)
    if followup and profile=='adena':records=(*records,*FOLLOWUP_ADENA)
    lo,hi,pairs=build_pair_index(records,height,allow_baseline_padding=height==12)
    a,b=THRESHOLDS[profile]
    # Do not hide a conflicting known letter/word segmentation merely
    # because the caller expects a number.
    def merge(t,extra):
        base=frozen_index(profile_index(profile,t,height),
                          legacy_numeric_index(profile,t,height),preserve_existing=False)
        return frozen_index(base,extra,preserve_existing=False)
    return merge(a,lo),merge(b,hi),pairs

def decode_field(low,high,field,*,temporal=False,latest=False,reviewed=False,followup=False):
    if field not in FIELDS:return None,'unsupported_field'
    profile,height=FIELDS[field]
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
            or low.shape!=high.shape or low.shape[0]!=height
            or not 1<=low.shape[1]<=70):
        return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    a,b,pairs=numeric_index(field,temporal,latest,reviewed,followup)
    t1,t2=THRESHOLDS[profile]
    def lookup(p,t,h):return a if t==t1 else b if t==t2 else {}
    value,reason=decode_observed_masks(low,high,profile,4,lookup,pairs)
    if value is None:return None,reason
    # Exactly one to seven digits; a comma is allowed only in the XP
    # field, and only when every following group has three digits.
    plain=r'(?:0|[1-9][0-9]{0,6})'
    grouped=r'[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2}'
    if not (re.fullmatch(plain,value) or field=='xp' and re.fullmatch(grouped,value)):
        return None,'numeric_grammar'
    digits=value.replace(',','')
    if len(digits)>7 or (field!='sp' and digits=='0'):return None,'numeric_grammar'
    return int(digits),'verified'


def coverage_summary():
    """Static numeric witness coverage, not recognition accuracy.

    Distinguish missing observed pairs from known but conflicting labels.
    A uniquely labelled isolated shape may still fail full segmentation.
    """
    results=[]
    for field in FIELDS:
        for mode,temporal,latest,reviewed,followup in (('baseline',False,False,False,False),('temporal',True,False,False,False),('expanded_06357',True,True,False,False),('reviewed_06357',True,True,True,False),('followup_06357',True,True,True,True)):
            a,b,pairs=numeric_index(field,temporal,latest,reviewed,followup)
            expected=set('0123456789'+(',' if field=='xp' else ''))
            observed=set();unique=set();conflicted=set();total=0
            for w,bucket in pairs.items():
                for (lo,hi),labels in bucket.items():
                    total+=1
                    observed.update(labels)
                    if len(labels)==1 and a[w][lo]==b[w][hi]==labels:
                        unique.update(labels)
                    else:conflicted.update(labels)
            results.append(dict(field=field,mode=mode,
                distinct_pairs=total,observed_labels=sorted(observed),
                unambiguous_isolated_labels=sorted(unique),
                conflicting_labels=sorted(conflicted),
                missing_labels=sorted(expected-observed),
                labels_without_unique_pair=sorted(expected-unique)))
    return dict(profiles=results,scope='Static exact observed pairs and isolated threshold-label conflicts; no full-field accuracy claim.')
