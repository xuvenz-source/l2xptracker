"""Replay bounded packed colour and numerical evidence without game RGB.

Only the historical exact thresholds are compared. The symmetric endpoint
hypothesis is research-only: nested masks are correlated, not two
independent witnesses. Neither numerical labels nor ratios select its edge.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import zipfile
import numpy as np
from vitals import paired_endpoint_fraction,_endpoint_anchor,_endpoint_geometry
from glyph_core import unpack_mask
from vital_disagreement_audit import _valid_pair
from diagnostic_json import strict_loads

LIMIT=4*1024*1024
COHORTS=('history','missing_fill_history','success_controls')

def packed_profile(profile,h,w):
    raw=profile.get('packed_hex')
    size=(h*w+7)//8
    if not isinstance(raw,str) or len(raw)!=2*size:
        raise ValueError('Invalid packed fill size')
    data=bytes.fromhex(raw)
    if len(data)!=size or (h*w%8 and data[-1]&((1<<(8-h*w%8))-1)):
        raise ValueError('Invalid packed fill padding')
    mask=unpack_mask(data,h,w)
    for key,actual in (('column_counts',mask.sum(0)),('row_counts',mask.sum(1))):
        values=profile.get(key)
        if (not isinstance(values,list) or len(values)!=len(actual)
                or any(type(v) is not int for v in values)
                or values!=actual.tolist()):
            raise ValueError('Packed fill occupancy disagrees')
    return mask

def symmetric_endpoint(low,high):
    """Same bounded geometry with one-row quorum at each threshold."""
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
            or low.shape!=high.shape or not 5<=low.shape[0]<=26
            or not 65<=low.shape[1]<=512):
        return None,'geometry'
    if np.any(low & ~high):return None,'non_nested'
    active,reason=_endpoint_anchor(low)
    if active is None:return None,reason
    return _endpoint_geometry(low,high,active,(1,1))

def inspect_observation(entry,cohort):
    fill=entry if cohort=='missing_fill_history' else entry.get('fill_colour_comparison')
    if not isinstance(fill,dict):raise ValueError('Missing fill comparison')
    h,w=fill.get('height'),fill.get('width')
    if type(h) is not int or type(w) is not int or not 5<=h<=26 or not 65<=w<=512:
        raise ValueError('Invalid fill dimensions')
    profiles=fill.get('profiles')
    if (not isinstance(profiles,list) or len(profiles)!=3
            or any(not isinstance(p,dict) for p in profiles)
            or [p.get('profile') for p in profiles]!=['production','moderate','relaxed']):
        raise ValueError('Unexpected fill profiles')
    low,high=(packed_profile(p,h,w) for p in profiles[:2])
    numeric=entry if cohort=='history' else entry.get('numeric_comparison',{})
    thresholds=numeric.get('thresholds',[]) if isinstance(numeric,dict) else []
    pair=None
    if isinstance(thresholds,list) and len(thresholds)==2 and all(isinstance(t,dict) for t in thresholds):
        a,b=thresholds
        if (a.get('threshold')==140 and b.get('threshold')==175
                and a.get('reason')==b.get('reason')=='verified'
                and _valid_pair(a.get('decoded_pair')) and a['decoded_pair']==b.get('decoded_pair')):
            pair=tuple(a['decoded_pair'])
    baseline,why=paired_endpoint_fraction(low,high)
    symmetric,reason=symmetric_endpoint(low,high)
    def result(value,status):
        delta=None if pair is None or value is None else value-pair[0]/pair[1]
        return dict(fraction=value,reason=status,ratio_difference=delta,
                    outcome='abstained' if value is None else 'unlabelled' if delta is None
                    else 'compatible' if abs(delta)<=.04 else 'incompatible')
    return dict(pair=pair,baseline=result(baseline,why),symmetric=result(symmetric,reason),
                distinct_key=(h,w,profiles[0]['packed_hex'],profiles[1]['packed_hex'],pair))

def replay(document):
    source=document.get('vital_native_misses') if isinstance(document,dict) else None
    if not isinstance(source,dict):raise ValueError('Missing vital diagnostics')
    groups=[]
    for cohort in COHORTS:
        group=source.get(cohort,{})
        if not isinstance(group,dict) or set(group)-{'hp','mp'}:raise ValueError('Invalid vital cohort')
        for kind,entries in sorted(group.items()):
            if not isinstance(entries,list) or len(entries)>64:raise ValueError('Invalid observation history')
            rows=[inspect_observation(e,cohort) for e in entries]
            distinct={r['distinct_key'] for r in rows}
            for r in rows:r.pop('distinct_key')
            groups.append(dict(cohort=cohort,kind=kind,observations=len(rows),
                distinct_fill_and_pair=len(distinct),
                baseline=dict(Counter(r['baseline']['outcome'] for r in rows)),
                symmetric=dict(Counter(r['symmetric']['outcome'] for r in rows)),details=rows))
    return dict(groups=groups,scope='Offline correlated numerical and colour comparison; no independent truth or live authority.')

def read_document(path):
    path=Path(path)
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as archive:
            entries=[x for x in archive.infolist() if x.filename=='l2-tahoma-diagnostics.json']
            if len(entries)!=1 or entries[0].file_size>LIMIT:raise ValueError('Missing or oversized diagnostic member')
            with archive.open(entries[0]) as stream:raw=stream.read(LIMIT+1)
    else:
        with path.open('rb') as stream:raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('Oversized diagnostics')
    return strict_loads(raw.decode('utf-8'))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('diagnostics')
    print(json.dumps(replay(read_document(p.parse_args().diagnostics)),indent=2))
