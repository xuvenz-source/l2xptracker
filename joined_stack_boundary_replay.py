"""Full yellow stack research: strict context and quantity, exact name paths.

This module has no runtime callers and cannot approve a tracked event.
The wider index comes from selected replay evidence, not a held-out test.
"""
from unittest.mock import patch
from collections import Counter
import numpy as np
import paired_glyphs as paired
from joined_glyph_1106_replay import observations,overlay
from joined_boundary_replay import compare_paths
from shared_item import (_aligned_item_layout,paired_personal_stack_details,
                         item_candidate_details,shadow_stack_corroboration)
from yellow_stack_06346_1106_data import cases as new
from yellow_stack_06346_data import cases as old


def research_reader(lookup):
    """Allow at most one independently verified contraction per sentence."""
    shifts=[]
    def read(low,high,profile):
        word,reason=paired.paired_word_details(low,high,profile)
        if word is not None or reason!='no_common_segmentation':return word,reason
        word,why=compare_paths(low,high,profile,lookup)
        if word is None or why!='one_column_shift':return None,reason
        if not word.replace('.','').isascii() or not word.replace('.','').isalpha():
            return None,'nonalphabetic_shift'
        if shifts:return None,'multiple_name_shifts'
        shifts.append(word)
        return word,why
    return read,shifts


def run():
    original=paired.profile_index
    indexes,variants=overlay(observations(include_earlier=True),original)
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else original(p,t,h)
    cohort=[('1106/'+str(s),e,r,v) for s,e,r,v,_ in new()]
    cohort.extend(old())
    def evaluate(adaptive):
        rows=[];false_controls=[]
        def decode(row):
            if not adaptive:
                result,reason=paired_personal_stack_details(row,'adena')
                return result,reason,[]
            reader,shifts=research_reader(lookup)
            result,reason=paired_personal_stack_details(row,'adena',_name_reader=reader)
            return result,reason,shifts
        for source,expected,row,reads in cohort:
            candidate,reason,shifts=decode(row)
            pooled,_=item_candidate_details(row,'adena')
            gate=shadow_stack_corroboration(candidate,None if candidate is None else candidate[0],reads)
            if candidate is not None and pooled is not None and candidate!=pooled:gate='pooled_conflict'
            rows.append(dict(source=source,expected=expected,
                             candidate=None if candidate is None else candidate[1][1],
                             reason=reason,shifts=shifts,gate=gate))
            edge=row.copy();edge[0,0]=(255,255,0)
            controls=[('blank',np.zeros_like(row)),('edge',edge),('mirror',row[:,::-1].copy())]
            layout=_aligned_item_layout(row,'adena')
            if layout is not None:
                _,_,spans=layout
                for i,name in ((0,'recipient_missing'),(3,'number_missing')):
                    missing=row.copy()
                    a,b=spans[i];missing[:,a:b]=0
                    controls.append((name,missing))
            for name,invalid in controls:
                if decode(invalid)[0] is not None:false_controls.append((source,name))
        return dict(rows=rows,complete=sum(r['candidate'] is not None for r in rows),
                    gates=dict(Counter(r['gate'] for r in rows)),
                    controls=sum(3+(2 if _aligned_item_layout(row,'adena') is not None else 0) for _,_,row,_ in cohort),
                    false_controls=false_controls)
    paired._paired_packed.cache_clear()
    try:
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            strict=evaluate(False)
            adaptive=evaluate(True)
    finally:paired._paired_packed.cache_clear()
    return dict(scope=__doc__.strip(),strict=strict,adaptive=adaptive)
