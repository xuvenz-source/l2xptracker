"""Offline exact numeric pair gap inspection, not a candidate or training tool.

Isolated column runs only. A joined/split digit may occupy multiple runs;
no expected text is used to choose boundaries or labels. Known individual
threshold labels do not prove that their combination was witnessed.
"""
from collections import Counter
import numpy as np
from glyph_core import column_spans
from observed_numeric_pairs import FIELDS,numeric_index,decode_field


def inspect_field(low,high,field,*,reviewed=False,followup=False):
    if (field not in FIELDS or not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or low.shape[0]!=FIELDS[field][1] or not 1<=low.shape[1]<=70):
        return dict(status='geometry',runs=[])
    if np.any(high & ~low):return dict(status='non_nested',runs=[])
    if not low[:,0].any() or not low[:,-1].any():return dict(status='boundary',runs=[])
    a,b,pairs=numeric_index(field,True,True,reviewed,followup)
    rows=[]
    for left,right in column_spans(np.flatnonzero(low.any(0)),1):
        w=right-left
        lo,hi=(np.packbits(m[:,left:right]).tobytes() for m in (low,high))
        one=a.get(w,{}).get(lo,());two=b.get(w,{}).get(hi,())
        witness=pairs.get(w,{}).get((lo,hi),())
        if not one or not two:status='unknown_threshold_shape'
        elif len(one)!=1 or len(two)!=1 or one!=two:status='threshold_label_conflict'
        elif not witness:status='unwitnessed_pair'
        elif witness!=one:status='witness_conflict'
        else:status='witnessed'
        rows.append(dict(left=left,right=right,status=status,low_labels=sorted(one),
                         high_labels=sorted(two),witness_labels=sorted(witness),
                         low_hex=lo.hex(),high_hex=hi.hex()))
    value,reason=decode_field(low,high,field,latest=True,reviewed=reviewed,followup=followup)
    return dict(status='inspected',runs=rows,counts=dict(Counter(r['status'] for r in rows)),
                candidate=value,reason=reason,
                scope='Isolated run inspection only; joined or split glyphs may require full segmentation. No automatic learning.')
