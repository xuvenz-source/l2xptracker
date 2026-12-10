"""Offline coverage audit of failed target words, using exact native indexes.

A contiguous low-threshold ink run may contain joined letters; no inferred
cuts, label exports, corpus writes or presence/identity authority. Counts
are descriptive, not accuracy measurements or independent training samples.
"""
from collections import Counter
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


class GlyphCoverageAudit:
    def __init__(self):
        self.words=Counter()
        self.runs=Counter()
        self.unique=set()
        self.unique_counts=Counter()

    def inspect(self,layout):
        """Accept a validated profile layout; inspect only failed words."""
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
            output.append(row)
        return output

    def summary(self):
        def by_height(counter):
            return {str(h):{status:n for (height,status),n in sorted(counter.items()) if height==h}
                    for h in sorted({height for height,_ in counter})}
        return dict(words=by_height(self.words),failed_word_runs=by_height(self.runs),
                    unique_failed_word_runs=by_height(self.unique_counts),
                    note='8px followup and 10px temporal observed profiles; failed-word contiguous runs only. Joined runs are not single letters. A witnessed run does not prove a unique full-word path. Unique counts deduplicate exact height/width/threshold masks within this report, not independent sessions.')
