"""Offline fill geometry experiment; never imported by live recognition.

Measure the production colour mask only within the contiguous vertical
band supported by the left-hand coloured track. No numeric pair is used
to choose a band or an endpoint. Compare against the existing production
geometry rather than replacing it; calibration padding and glyph overlap
can both alter apparent occupancy.
"""
from collections import Counter
import numpy as np
from vitals import _fill_geometry,compatible_pair


def anchored_band_fraction(mask):
    if (not isinstance(mask,np.ndarray) or mask.ndim!=2 or mask.dtype!=bool
            or not 5<=mask.shape[0]<=26 or not 65<=mask.shape[1]<=512):
        return None,'geometry'
    h,w=mask.shape
    # The left eight columns are outside the centre numeric text in
    # these recorded compact bars. Require a continuous strong anchor.
    active=np.flatnonzero(mask[:,:8].sum(1)>=4)
    if len(active)<max(5,(3*h+4)//5):return None,'weak_anchor'
    if active[-1]-active[0]+1!=len(active):return None,'split_anchor'
    columns=mask[active].sum(0)
    qualifying=np.flatnonzero(columns>=max(2,round(len(active)*.3)))
    # Do not accept a detached island through the more permissive
    # historical 75-column gap limit. No interpolation of absent ink.
    if len(qualifying)>1 and np.max(np.diff(qualifying))>2*len(active):
        return None,'detached_tail'
    return _fill_geometry(columns,len(active))


def cohorts():
    from bundle_06347_1328_vitals import cases as first
    from bundle_06347_1441_vitals import cases as second
    from bundle_06348_1457_vitals import cases as third
    from vital_digits import exact_native_pair
    for i,kind,gray,masks in first():
        yield '1328',i,'miss',kind,exact_native_pair(gray),masks
    for i,(kind,pair,_,gray,masks) in enumerate(second()):
        yield '1441',i,'miss',kind,pair,masks
    for i,(cohort,kind,pair,_,gray,masks) in enumerate(third()):
        yield '1457',i,'success' if cohort=='success' else 'miss',kind,pair,masks


def run():
    counts=Counter();rows=[]
    for bundle,index,cohort,kind,pair,masks in cohorts():
        production,_=_fill_geometry(masks[0].sum(0),masks[0].shape[0])
        candidate,reason=anchored_band_fraction(masks[0])
        original=compatible_pair(pair,production)
        alternative=compatible_pair(pair,candidate)
        counts[bundle,cohort,'total']+=1
        counts[bundle,cohort,'production']+=int(original)
        counts[bundle,cohort,'anchored']+=int(alternative)
        rows.append(dict(bundle=bundle,index=index,cohort=cohort,kind=kind,pair=pair,
                         production=production,anchored=candidate,reason=reason,
                         original_compatible=original,anchored_compatible=alternative))
    return dict(scope='Offline selected observations; duplicates possible. Numeric ratios assess compatibility only, never select a colour endpoint. No runtime authority.',
                counts=[dict(bundle=b,cohort=c,metric=m,count=v) for (b,c,m),v in sorted(counts.items())],
                rows=rows)


if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=2))
