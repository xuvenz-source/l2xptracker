"""Offline exact paired status digits, 0.63.57 missing upper row of 3.

The lower mask supplies the complete observed baseline; the upper mask
must match the exact recorded degraded shape at that same alignment.
No pixels are filled in. Never overrides a known high-threshold label.
"""
from collections import Counter
from vital_pair_witness import compare,LOW,HIGH
from replay_vital_evidence import unpack_profile,shape_of,observations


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
