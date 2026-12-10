"""Offline HP/MP glyph review: independent native thresholds, no fill authority."""
from collections import Counter
import numpy as np
from glyph_core import column_spans
from glyph_review_queue import ReviewQueue
from vital_digits import LOOKUP,decode
from font_library import mask_string
from vital_pair_witness import compare


def bounds(mask):
    ys=np.flatnonzero(mask.any(1))
    return None if not len(ys) else (int(ys[0]),int(ys[-1])+1)


class VitalGlyphCoverage:
    def __init__(self):
        self.queues={k:ReviewQueue(('vital-glyph-v1:'+k+':').encode('ascii')) for k in ('hp','mp')}
        self.reasons={k:Counter() for k in self.queues}
        self.runs={k:Counter() for k in self.queues}
        self.samples=Counter()

    def inspect_record(self,record,kind,*,sample_id=None):
        from replay_vital_evidence import shape_of,unpack_profile
        if record is None:
            self.samples[kind]+=1
            self.reasons[kind]['unavailable']+=1
            return
        shape=shape_of(record,1,28,1,100)
        entries=record['thresholds']
        if [t.get('threshold') for t in entries]!=[140,175]:
            raise ValueError('Unexpected numeric thresholds')
        low,high=(unpack_profile(t,shape) for t in entries)
        self.inspect(low,high,kind,sample_id=sample_id)

    def inspect(self,low,high,kind,*,sample_id=None):
        if kind not in self.queues:raise ValueError('Unsupported vital kind')
        self.samples[kind]+=1
        sample=self.samples[kind]
        counts=self.reasons[kind]
        if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
                or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
                or low.shape!=high.shape or not 10<=low.shape[0]<=16
                or not 40<=low.shape[1]<=100):
            counts['geometry']+=1;return
        if np.any(high & ~low):
            counts['non_nested']+=1;return
        if any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in (low,high)):
            counts['edge_pixels']+=1;return
        spans=column_spans(np.flatnonzero(low.any(0)),1)
        if (not 3<=len(spans)<=15 or
                abs((spans[0][0]+spans[-1][1]-1)/2-(low.shape[1]-1)/2)>12):
            counts['layout']+=1;return
        # Compare existing whole-field readers before inspecting local ink.
        # Only HP has a reviewed provisional paired witness; no MP transfer.
        if kind=='hp':
            result=compare(low,high)
            if result['reason'] in ('baseline','observed_pair'):
                counts[result['reason']]+=1;return
        a,b=decode(low,140),decode(high,175)
        if a is not None and a==b:
            counts['baseline']+=1;return
        counts['threshold_conflict' if a is not None and b is not None else
               'both_unverified' if a is None and b is None else 'single_threshold']+=1
        q=self.queues[kind]
        # Deduplicate the entire tight field without using screen offset.
        top,bottom=bounds(low);left,right=spans[0][0],spans[-1][1]
        field=q.shape_id(bottom-top,right-left,*(np.packbits(m[top:bottom,left:right]).tobytes() for m in (low,high)))
        for left,right in spans:
            lo,hi=low[:,left:right],high[:,left:right]
            top,bottom=bounds(lo);hb=bounds(hi)
            first=LOOKUP[140].get(mask_string(lo[top:bottom]))
            second=None if hb is None else LOOKUP[175].get(mask_string(hi[hb[0]:hb[1]]))
            if hb is None:status='missing_high_ink'
            elif not hi[:,0].any() or not hi[:,-1].any() or not hi.any(0).all():status='high_column_geometry'
            elif first is None or second is None:
                status='missing_both' if first is None and second is None else 'missing_low' if first is None else 'missing_high'
            elif first!=second:status='threshold_conflict'
            else:status='independent_agreement'
            self.runs[kind][status]+=1
            if status=='independent_agreement':continue
            key=(bottom-top,right-left,*(np.packbits(m[top:bottom]).tobytes() for m in (lo,hi)))
            q.record(key,status,field,sample,dict(sample_id=sample_id,sample_ordinal=sample,
                        start=left,stop=right,top=top,bottom=bottom))

    def summary(self):
        return dict(profiles={k:dict(samples=self.samples[k],reasons=dict(self.reasons[k]),
                    failed_field_runs=dict(self.runs[k]),review_queue=self.queues[k].report())
                    for k in self.queues},
                    scope='Native 140/175 luminance masks; separate HP/MP review. HP observed-pair recovery is numeric-only here, not fill compatibility. No amounts, proposed labels, raw masks or live authority in this report.')
