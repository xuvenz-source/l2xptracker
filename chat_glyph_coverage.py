"""Shared offline review of unresolved chat word runs by colour profile."""
from collections import Counter
import numpy as np
from glyph_core import column_spans
from glyph_review_queue import ReviewQueue,run_status
from paired_glyphs import THRESHOLDS,profile_index,paired_word_details
from observed_glyph_pairs import observed_index

PROFILES=('item','adena','consumable')


def review_indexes(profile,height,temporal):
    if profile=='item':
        t1,t2=THRESHOLDS[profile]
        return profile_index(profile,t1,height),profile_index(profile,t2,height),{}
    return observed_index(profile,height,temporal)


class ChatGlyphCoverage:
    def __init__(self):
        self.queues={p:ReviewQueue(('chat-glyph-v1:'+p+':').encode('ascii')) for p in PROFILES}
        self.rows={p:Counter() for p in PROFILES}
        self.words={p:Counter() for p in PROFILES}
        self.runs={p:Counter() for p in PROFILES}
        self.samples=Counter()

    def reject(self,profile,reason):
        self.samples[profile]+=1
        self.rows[profile][reason]+=1

    def inspect(self,layout,profile,results,*,sample_id=None,temporal=True):
        if profile not in PROFILES:raise ValueError('Unsupported chat profile')
        low,high,spans=layout
        if len(spans)!=len(results):raise ValueError('Token count mismatch')
        self.samples[profile]+=1
        sample=self.samples[profile]
        self.rows[profile]['inspected']+=1
        h=low.shape[0]
        a,b,pairs=review_indexes(profile,h,temporal)
        q=self.queues[profile]
        for (left,right),result in zip(spans,results):
            reason=result['reason']
            self.words[profile][reason]+=1
            if result['candidate'] is not None or reason not in (
                'boundary','no_common_segmentation','ambiguous_segmentation','independent_path_conflict'):
                continue
            lo,hi=low[:,left:right],high[:,left:right]
            word=q.shape_id(h,right-left,np.packbits(lo).tobytes(),np.packbits(hi).tobytes())
            for x,y in column_spans(np.flatnonzero(lo.any(0)),1):
                l,r=(np.packbits(m[:,x:y]).tobytes() for m in (lo,hi))
                status=run_status(l,r,y-x,a,b,pairs)
                # Green currently has independent exact threshold indexes,
                # not a reviewed same-capture pair corpus. Do not treat
                # their lack of witnesses as a missing-glyph defect.
                if profile=='item' and status=='unwitnessed_pair':
                    status='independent_agreement'
                self.runs[profile][status]+=1
                if status!='independent_agreement':
                    q.record((h,y-x,l,r),status,word,sample,
                             dict(sample_id=sample_id,sample_ordinal=sample,
                                  word_start=left,word_stop=right,start=left+x,stop=left+y))

    def summary(self):
        return dict(profiles={p:dict(policy='independent_thresholds' if p=='item' else 'observed_pairs_temporal',
                    samples=self.samples[p],rows=dict(self.rows[p]),words=dict(self.words[p]),
                    failed_word_runs=dict(self.runs[p]),review_queue=self.queues[p].report())
                    for p in PROFILES},
                    scope='Exact offline chat word coverage, not item grammar, quantity or reward authorization. Coordinates are row columns; no candidate strings or mask bytes in queues.')


def inspect_green_row(row,*,coverage=None,sample_id=None):
    """Separate green profile: independent exact thresholds, not witnessed pairs."""
    from shared_item import _item_layout_details
    layout,reason=_item_layout_details(row,'item')
    if layout is None:
        if coverage is not None:coverage.reject('item',reason)
        return dict(status=reason,words=[],candidate=None)
    low,high,spans=layout
    if not 4<=len(spans)<=20:
        if coverage is not None:coverage.reject('item','word_count')
        return dict(status='word_count',words=[],candidate=None)
    words=[]
    for left,right in spans:
        value,why=paired_word_details(low[:,left:right],high[:,left:right],'item')
        words.append(dict(candidate=value,reason=why,width=right-left))
    if coverage is not None:coverage.inspect(layout,'item',words,sample_id=sample_id)
    candidate=' '.join(w['candidate'] for w in words) if all(w['candidate'] is not None for w in words) else None
    return dict(status='inspected',words=words,candidate=candidate,
                scope='Independent exact green word comparison; no live reward authorization.')
