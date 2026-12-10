"""Offline exact paired status digits, 0.63.57 missing upper row of 3.

The lower mask supplies the complete observed baseline; the upper mask
must match the exact recorded degraded shape at that same alignment.
No pixels are filled in. Never overrides a known high-threshold label.
"""
from collections import Counter
import numpy as np
from vital_digits import decode
from font_library import mask_string
from replay_vital_evidence import unpack_profile,shape_of,observations
from vitals import compatible_pair

LOW='01110/10001/00001/00110/00001/00001/10001/01110'
HIGH='00000/10001/00001/00010/00001/00001/10001/01110'


def compare(low,high,fraction=None):
    """Both full decodes, with one recorded aligned exception for unknown ink."""
    def result(base,candidate,why,used=0):
        return dict(baseline=base,candidate=candidate,reason=why,witnesses=used,
                    baseline_compatible=compatible_pair(base,fraction),
                    candidate_compatible=compatible_pair(candidate,fraction))
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or not 10<=low.shape[0]<=16 or not 40<=low.shape[1]<=100):
        return result(None,None,'geometry')
    if np.any(high & ~low):return result(None,None,'non_nested')
    first=decode(low,140)
    if first is None:return result(None,None,'low_unverified')
    second=decode(high,175)
    if second is not None:
        return result(first if first==second else None,first if first==second else None,
                      'baseline' if first==second else 'threshold_conflict')
    used=0
    def witness(left,right,top,bottom):
        nonlocal used
        if right-left!=5 or bottom-top!=7 or top<2:return None
        if (mask_string(low[top-1:bottom,left:right])!=LOW or
                mask_string(high[top-1:bottom,left:right])!=HIGH):return None
        # Preserve exact isolated lower bounds too, not just a subrectangle.
        if low[:top-1,left:right].any() or low[bottom:,left:right].any():return None
        if low[:,left-1].any() or low[:,right].any():return None
        used+=1
        return '3',top-1,bottom
    candidate=decode(high,175,_unknown_for=witness)
    if candidate is None or candidate!=first or used!=1:
        return result(None,None,'pair_unverified')
    return result(None,candidate,'observed_pair',used)


def replay(document):
    source=document['vital_native_misses'];counts=Counter();rows=[];indices=Counter()
    cohorts={'native':'history','missing':'missing_fill_history','control':'success_controls'}
    for category,kind,entry in observations(source,recent=False):
        cohort=cohorts[category];i=indices[cohort,kind];indices[cohort,kind]+=1
        numeric=entry if category=='native' else entry.get('numeric_comparison')
        if numeric is None:continue
        shape=shape_of(numeric,1,28,1,100)
        thresholds=numeric['thresholds']
        if [t.get('threshold') for t in thresholds]!=[140,175]:raise ValueError('Unexpected numeric thresholds')
        low,high=(unpack_profile(t,shape) for t in thresholds)
        fraction=entry.get('fraction') if category=='control' else numeric.get('fill_fraction')
        r=compare(low,high,fraction)
        counts[cohort,kind,r['reason']]+=1
        rows.append(dict(cohort=cohort,kind=kind,index=i,**r))
    return dict(rows=rows,counts=[dict(cohort=c,kind=k,reason=r,count=n) for (c,k,r),n in sorted(counts.items())],
                scope='Offline observed numeric glyph-pair comparison; fill and live authority unchanged.')


if __name__=='__main__':
    import argparse,json
    from vital_endpoint_replay import read_document
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('diagnostics')
    print(json.dumps(replay(read_document(parser.parse_args().diagnostics)),indent=2))
