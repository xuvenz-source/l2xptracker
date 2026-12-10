"""Offline joined-glyph investigation of the 11:06 yellow evidence.

Only human-reviewed fragments at the audited boundaries are candidates.
The overlay is never imported by production. Repeated full captures are
not necessarily independent glyph shapes or a held-out accuracy sample.
"""
from collections import defaultdict
from immutable_glyph_index import mutable_index_copy
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
from glyph_gap_audit import audit_pair
from shared_item import (_aligned_item_layout,item_candidate_details,
                         paired_personal_stack_details,recover_strict_yellow_stack)
from yellow_stack_06346_1106_data import cases as new_cases
from yellow_stack_06346_data import cases as old_cases


def observations(*,include_earlier=False):
    cohort=[(str(source),expected,row,reads) for source,expected,row,reads,_ in new_cases()]
    if include_earlier:
        cohort.extend(old_cases())
    for source,expected,row,reads in cohort:
        if expected[1]!='Wooden Arrow':continue
        layout=_aligned_item_layout(row,'adena')
        if layout is None:raise ValueError('Evidence geometry changed')
        lo,hi,spans=layout
        for i,word,fragment in ((4,'Wooden','W'),(5,'Arrow.','ow')):
            a,b=spans[i]
            masks=(lo[:,a:b],hi[:,a:b])
            audit=audit_pair(*masks,'adena',word,paired.profile_index)
            for t,mask,report in zip((180,195),masks,(audit['low'],audit['high'])):
                if report['status']!='review_gap' or report['expected_fragment']!=fragment:continue
                start,stop=report['start'],report['stop']
                part=mask[:,start:stop]
                if not part[:,0].any() or not part[:,-1].any():continue
                if start and mask[:,start-1].any():continue
                if stop<mask.shape[1] and mask[:,stop].any():continue
                yield (source,t,fragment,part.shape[0],part.shape[1],np.packbits(part).tobytes())


def overlay(records,lookup):
    """Only repeated exact masks with one label and no known label conflict."""
    labels=defaultdict(set);sources=defaultdict(set)
    for source,t,label,h,w,bits in records:
        key=(t,h,w,bits)
        labels[key].add(label);sources[key].add(source)
    indexes={};report=[]
    for (t,h,w,bits),names in sorted(labels.items()):
        original=lookup('adena',t,h)
        existing=original.get(w,{}).get(bits,set())
        eligible=len(names)==1 and len(sources[(t,h,w,bits)])>=2 and not existing
        entry=dict(threshold=t,height=h,width=w,hex=bits.hex(),labels=sorted(names),
                   sources=sorted(sources[(t,h,w,bits)]),existing=sorted(existing),eligible=eligible)
        report.append(entry)
        if eligible:
            key=('adena',t,h)
            if key not in indexes:indexes[key]=mutable_index_copy(original)
            index=indexes[key]
            index.setdefault(w,{})[bits]=set(names)
    return indexes,report


def run(*,include_earlier=False):
    records=list(observations(include_earlier=include_earlier))
    original=paired.profile_index
    indexes,report=overlay(records,original)
    cohort=[('1106/'+str(s),e,r,v) for s,e,r,v,_ in new_cases()]
    cohort.extend(old_cases())
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else original(p,t,h)
    def evaluate():
        rows=[];false_controls=[]
        for source,expected,row,reads in cohort:
            pooled,_=item_candidate_details(row,'adena')
            candidate,reason=paired_personal_stack_details(row,'adena')
            recovered=recover_strict_yellow_stack(row,reads,pooled)
            rows.append(dict(source=source,expected=expected,candidate=None if candidate is None else candidate[1][1],
                             reason=reason,recovered=recovered))
            edge=row.copy();edge[0,0]=(255,255,0)
            for name,invalid in (('blank',np.zeros_like(row)),('edge',edge),('mirror',row[:,::-1].copy())):
                if paired_personal_stack_details(invalid,'adena')[0] is not None:
                    false_controls.append((source,name))
        return dict(rows=rows,complete=sum(r['candidate'] is not None for r in rows),
                    recoveries=sum(r['recovered'] is not None for r in rows),
                    controls=3*len(rows),false_controls=false_controls)
    paired._paired_packed.cache_clear()
    try:
        baseline=evaluate()
        paired._paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            expanded=evaluate()
    finally:paired._paired_packed.cache_clear()
    return dict(observations=len(records),variants=report,baseline=baseline,expanded=expanded)
