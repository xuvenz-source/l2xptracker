"""Offline 10x155 HP dim-band hypothesis; not a live fill estimator.

The production mask is empty in the reviewed missing-fill captures.
Moderate retains two separate runs on three bottom rows; relaxed retains
an endpoint over three higher rows but has a noisy distant bottom tail.
No numeric ratio selects the geometry. Do not generalize to other crops.
"""
from collections import Counter
import numpy as np
from glyph_core import column_spans
from vital_endpoint_replay import packed_profile,read_document,inspect_observation,COHORTS
from vitals import FILL_PROFILES


def dim_band(production,moderate,relaxed,kind):
    masks=(production,moderate,relaxed)
    if kind!='hp' or any(not isinstance(m,np.ndarray) or m.dtype!=bool or m.shape!=(10,155) for m in masks):
        return None,'geometry'
    if np.any(production & ~moderate) or np.any(moderate & ~relaxed):return None,'non_nested'
    if production.any():return None,'production_present'
    if moderate[:7].any() or not np.all(moderate[7:]==moderate[7]):return None,'moderate_band'
    spans=column_spans(np.flatnonzero(moderate[7]),1)
    if len(spans)!=2 or spans[0]!=(2,9) or spans[1][0]!=22 or spans[1][1]-22<8:
        return None,'moderate_geometry'
    end=spans[1][1]
    # This narrowly reviewed dark pattern has background at the far end.
    # Compare the higher three relaxed rows; never select a row using HP.
    band=relaxed[5:8]
    if not band[:,1:9].all() or not band[:,25:end].all() or band[:,end:].any():
        return None,'relaxed_disagreement'
    if end<33 or end>50:return None,'unreviewed_endpoint'
    return end/155,'candidate'


def replay(document):
    source=document['vital_native_misses'];rows=[];counts=Counter()
    for cohort in COHORTS:
        for kind,entries in source.get(cohort,{}).items():
            if not isinstance(entries,list) or len(entries)>64:raise ValueError('Invalid observation history')
            for i,entry in enumerate(entries):
                fill=entry if cohort=='missing_fill_history' else entry.get('fill_colour_comparison')
                if not isinstance(fill,dict):continue
                h,w=fill['height'],fill['width']
                if type(h) is not int or type(w) is not int or not 5<=h<=26 or not 65<=w<=512:raise ValueError('Invalid fill dimensions')
                profiles=fill['profiles']
                if len(profiles)!=3 or [p.get('profile') for p in profiles]!=['production','moderate','relaxed']:
                    raise ValueError('Invalid colour profiles')
                for p,expected in zip(profiles,FILL_PROFILES[kind]):
                    if (p.get('channel_min_exclusive'),*p.get('contrast_min_exclusive',[]))!=expected:
                        raise ValueError('Unexpected colour thresholds')
                masks=tuple(packed_profile(p,h,w) for p in profiles)
                value,reason=dim_band(*masks,kind)
                pair=inspect_observation(entry,cohort)['pair']
                delta=None if pair is None or value is None else value-pair[0]/pair[1]
                outcome='abstained' if value is None else 'unlabelled' if delta is None else 'compatible' if abs(delta)<=.04 else 'incompatible'
                counts[cohort,kind,outcome]+=1
                rows.append(dict(cohort=cohort,kind=kind,index=i,pair=pair,fraction=value,reason=reason,outcome=outcome,ratio_difference=delta))
    return dict(rows=rows,counts=[dict(cohort=c,kind=k,outcome=o,count=n) for (c,k,o),n in sorted(counts.items())],
                scope='Narrow in-sample dim-band hypothesis. No live fill authority or independent ground truth.')


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('diagnostics')
    print(json.dumps(replay(read_document(p.parse_args().diagnostics)),indent=2))
