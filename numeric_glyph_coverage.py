"""Offline numeric glyph review queues, isolated by XP/SP/Adena field.

No numeric values, labels or packed mask bytes are exported by this
collector. Grammar failures are counted but are not glyph repair prompts.
"""
from collections import Counter
import numpy as np
from glyph_core import column_spans
from glyph_review_queue import ReviewQueue,run_status
from observed_numeric_pairs import FIELDS,numeric_index,decode_field


class NumericGlyphCoverage:
    def __init__(self):
        self.queues={field:ReviewQueue(('numeric-glyph-pair-v1:'+field+':').encode('ascii'))
                     for field in FIELDS}
        self.counts={field:Counter() for field in FIELDS}
        self.runs={field:Counter() for field in FIELDS}
        self.samples=Counter()

    def inspect(self,low,high,field,*,sample_id=None,result=None):
        if field not in FIELDS:raise ValueError('Unsupported numeric field')
        self.samples[field]+=1
        sample=self.samples[field]
        # Match the fixed latest staged decoder; labels never affect the
        # selected field geometry. Reuse its actual result when provided.
        value,reason=(decode_field(low,high,field,followup=True) if result is None else result)
        self.counts[field][reason]+=1
        if value is not None or reason not in ('boundary','no_common_segmentation',
                    'ambiguous_segmentation','independent_path_conflict'):
            return
        if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
                or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
                or low.shape!=high.shape or low.shape[0]!=FIELDS[field][1]
                or not 1<=low.shape[1]<=70 or np.any(high & ~low)):
            return
        a,b,pairs=numeric_index(field,False,False,False,True)
        queue=self.queues[field];h,w=low.shape
        word=queue.shape_id(h,w,np.packbits(low).tobytes(),np.packbits(high).tobytes())
        for left,right in column_spans(np.flatnonzero(low.any(0)),1):
            width=right-left
            lo,hi=(np.packbits(m[:,left:right]).tobytes() for m in (low,high))
            status=run_status(lo,hi,width,a,b,pairs)
            self.runs[field][status]+=1
            queue.record((h,width,lo,hi),status,word,sample,
                         dict(sample_id=sample_id,sample_ordinal=sample,start=left,stop=right))

    def summary(self):
        return dict(fields={f:dict(samples=self.samples[f],reasons=dict(self.counts[f]),
                    failed_field_runs=dict(self.runs[f]),review_queue=self.queues[f].report())
                    for f in FIELDS},
                    scope='Offline latest staged observed numeric profiles. Field-local coordinates, no inferred digits or reward authority. Review priority is not recognition accuracy.')
