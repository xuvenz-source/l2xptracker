"""Offline evaluation of the frozen paired endpoint comparison.

The 1328, 1441 and 1457 cohorts predate the 0525 tuning cohort. They are
historical controls, not prospective or independently labelled gameplay.
Keep repeated observations visible but count each exact paired-mask and
numeric-pair identity once in the combined denominator.
"""
from collections import Counter
import hashlib
import numpy as np
from fill_anchor_replay import cohorts
from vitals import _fill_from_mask,anchored_band_fraction,paired_endpoint_fraction,compatible_pair


def mask_identity(kind,masks):
    """Exact shape/profile identity; no text or pixels in the report."""
    return (kind,masks[0].shape,*(np.packbits(m).tobytes() for m in masks[:2]))


def evaluate(records):
    rows=[];unique={};claims={};counts=Counter()
    for bundle,index,cohort,kind,pair,masks in records:
        identity=mask_identity(kind,masks)
        pair=tuple(pair) if pair is not None else None
        key=(identity,pair)
        claims.setdefault(identity,set()).add(pair)
        production=_fill_from_mask(masks[0])
        anchored,_=anchored_band_fraction(masks[0])
        endpoint,reason=paired_endpoint_fraction(*masks[:2])
        if pair is None:
            status='numeric_unavailable'
        elif endpoint is None:
            status='endpoint_abstained'
        elif compatible_pair(pair,endpoint):
            status='compatible'
        else:
            status='incompatible'
        prior=compatible_pair(pair,production)
        row=dict(bundle=bundle,index=index,cohort=cohort,kind=kind,pair=pair,
                 production=production,anchored=anchored,endpoint=endpoint,reason=reason,
                 production_compatible=prior,anchored_compatible=compatible_pair(pair,anchored),
                 endpoint_status=status,duplicate=key in unique)
        rows.append(row)
        counts[bundle,cohort,status]+=1
        if key not in unique:unique[key]=row
    distinct=Counter()
    for row in unique.values():
        group='production_compatible' if row['production_compatible'] else 'production_unverified'
        distinct[group,row['endpoint_status']]+=1
    contradictions=sum(len({p for p in values if p is not None})>1 for values in claims.values())
    return dict(scope='Historical selected masks, not independently verified truth. Exact duplicates share a denominator; differing numeric claims for the same paired masks are separately flagged. No live recognition authority.',
                observations=len(rows),distinct_mask_claims=len(unique),distinct_paired_masks=len(claims),
                conflicting_numeric_claim_masks=contradictions,
                counts=[dict(bundle=b,cohort=c,status=s,count=n) for (b,c,s),n in sorted(counts.items())],
                distinct_counts=[dict(group=g,status=s,count=n) for (g,s),n in sorted(distinct.items())],
                rows=rows)


def run():
    return evaluate(cohorts())


if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=2))
