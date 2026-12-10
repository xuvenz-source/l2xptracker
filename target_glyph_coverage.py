"""Offline coverage audit of failed target words, using exact native indexes.

A contiguous low-threshold ink run may contain joined letters; no inferred
cuts, label exports, corpus writes or presence/identity authority. Counts
are descriptive, not accuracy measurements or independent training samples.
"""
from collections import Counter
from hashlib import sha256
import numpy as np
from glyph_core import column_spans
from paired_glyphs import decode_observed_masks


def run_status(low,high,width,a,b,pairs):
    """Classify an exact packed run, without returning any label."""
    one=a.get(width,{}).get(low,())
    two=b.get(width,{}).get(high,())
    if not one or not two:
        return 'missing_both' if not one and not two else 'missing_low' if not one else 'missing_high'
    common=set(one).intersection(two)
    if not common:return 'threshold_conflict'
    if len(one)!=1 or len(two)!=1:return 'ambiguous_label'
    witnesses=pairs.get(width,{}).get((low,high),())
    if not common.intersection(witnesses):return 'unwitnessed_pair'
    return 'witnessed'


def profile_indexes(height):
    """Fixed reviewed modes; never choose a profile by its candidate."""
    if height==8:
        from target_pairs_06357 import index
        return index(True,True,True)
    if height==10:
        from observed_target_pairs import index
        return index(10,True)
    raise ValueError('Unsupported target coverage profile')


REVIEW_LIMIT=50


def shape_id(height,width,low,high):
    """Domain-separated identity of exact masks; dimensions prevent padding aliases."""
    return sha256(b'target-glyph-pair-v1\\0'+bytes((height,))+width.to_bytes(2,'big')+low+high).hexdigest()


class GlyphCoverageAudit:
    def __init__(self):
        self.words=Counter()
        self.runs=Counter()
        self.unique=set()
        self.unique_counts=Counter()
        self.review={}
        self.sample_count=0

    def inspect(self,layout,*,sample_id=None):
        """Accept a validated profile layout; inspect only failed words."""
        self.sample_count+=1
        sample=self.sample_count
        low,high,spans=layout
        h=low.shape[0]
        a,b,pairs=profile_indexes(h)
        def lookup(p,t,height):
            if p!='target' or height!=h:return {}
            return a if t==160 else b if t==190 else {}
        output=[]
        for left,right in spans:
            lo,hi=low[:,left:right],high[:,left:right]
            value,reason=decode_observed_masks(lo,hi,'target',2 if h==8 else 3,
                        lookup,pairs,thresholds=(160,190),weak_edges=h==8)
            self.words[h,reason]+=1
            row=dict(start=left,stop=right,reason=reason,runs=[])
            if value is None:
                word_id=shape_id(h,right-left,np.packbits(lo).tobytes(),np.packbits(hi).tobytes())
                for x,y in column_spans(np.flatnonzero(lo.any(0)),1):
                    width=y-x
                    l=np.packbits(lo[:,x:y]).tobytes()
                    r=np.packbits(hi[:,x:y]).tobytes()
                    status=run_status(l,r,width,a,b,pairs)
                    self.runs[h,status]+=1
                    key=(h,width,l,r)
                    new=key not in self.unique
                    if new:
                        self.unique.add(key)
                        self.unique_counts[h,status]+=1
                    row['runs'].append(dict(start=left+x,stop=left+y,status=status,
                                            first_seen=new))
                    if status!='witnessed':
                        entry=self.review.get(key)
                        if entry is None:
                            entry=dict(id=shape_id(*key),height=h,width=width,status=status,
                                       occurrences=0,samples=0,last_sample=None,words=set(),
                                       first_example=dict(sample_id=sample_id,sample_ordinal=sample,
                                           word_start=left,word_stop=right,start=left+x,stop=left+y))
                            self.review[key]=entry
                        entry['occurrences']+=1
                        if entry['last_sample']!=sample:
                            entry['samples']+=1;entry['last_sample']=sample
                        entry['words'].add(word_id)
            output.append(row)
        return output

    def review_queue(self):
        """Rank distinct unresolved runs by affected exact word shapes first.

        A repeated target or word is not independent evidence. No proposed
        character labels, pixel bytes or automatic training are emitted.
        """
        entries=sorted(self.review.values(),key=lambda e:(-len(e['words']),-e['samples'],
                                                          -e['occurrences'],e['id']))
        rows=[]
        for e in entries[:REVIEW_LIMIT]:
            row={k:v for k,v in e.items() if k not in ('words','last_sample')}
            row['distinct_failed_word_shapes']=len(e['words'])
            rows.append(row)
        return dict(total=len(entries),omitted=max(0,len(entries)-REVIEW_LIMIT),limit=REVIEW_LIMIT,entries=rows,
                    note='Review priority, not expected accuracy gain. Repeated samples and distinct word shapes are not independent captures or verified labels.')

    def summary(self):
        def by_height(counter):
            return {str(h):{status:n for (height,status),n in sorted(counter.items()) if height==h}
                    for h in sorted({height for height,_ in counter})}
        return dict(words=by_height(self.words),failed_word_runs=by_height(self.runs),
                    unique_failed_word_runs=by_height(self.unique_counts),review_queue=self.review_queue(),
                    note='8px followup and 10px temporal observed profiles; failed-word contiguous runs only. Joined runs are not single letters. A witnessed run does not prove a unique full-word path. Unique counts deduplicate exact height/width/threshold masks within this report, not independent sessions.')
