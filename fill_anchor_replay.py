"""Offline replay of the diagnostic-only active-band fill comparison.

Measure the production colour mask only within the contiguous vertical
band supported by the left-hand coloured track. No numeric pair is used
to choose a band or an endpoint. Compare against the existing production
geometry rather than replacing it; calibration padding and glyph overlap
can both alter apparent occupancy.
"""
from collections import Counter
from vitals import _fill_geometry,compatible_pair,anchored_band_fraction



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
