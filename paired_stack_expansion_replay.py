"""Offline comparison of full yellow stack candidates.

The existing historical training sources are separate from the latest
0.63.46 replay fixtures. No new training labels, live index changes, or
acceptance authority. Reference labels are used for audits only.
"""
from collections import Counter
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
from glyph_gap_audit import audit_pair
from historical_glyph_batch2 import build_indexes
from historical_glyph_training import observations
from historical_context_data import observations as context_observations
from targeted_glyph_training import OBSERVATIONS
from fresh_targeted_glyph_data import OBSERVATIONS as FOLLOWUP
from shared_item import (_aligned_item_layout,item_candidate_details,
                         paired_personal_stack_details,shadow_stack_corroboration)
from yellow_stack_06346_data import cases


def run_expansion():
    cohort=list(cases())
    entries=tuple(record for record in (*observations(),*context_observations(),*OBSERVATIONS,*FOLLOWUP)
                  if record[1]=='adena')
    indexes,stats=build_indexes(entries)
    original=paired.profile_index

    def lookup(p,t,h):
        return indexes[(p,t,h)] if (p,t,h) in indexes else original(p,t,h)

    def evaluate():
        details=[]
        for source,expected,row,reads in cohort:
            pooled,_=item_candidate_details(row,'adena')
            candidate,reason=paired_personal_stack_details(row,'adena')
            gate=shadow_stack_corroboration(candidate,None if candidate is None else candidate[0],reads)
            if candidate is not None and pooled is not None and candidate!=pooled:gate='pooled_conflict'
            layout=_aligned_item_layout(row,'adena')
            audit=[]
            reference=['You','have','obtained',str(expected[2]),*expected[1].split()]
            reference[-1]+='.'
            if layout is not None:
                lo,hi,spans=layout
                if len(spans)==len(reference):
                    for i,((a,b),word) in enumerate(zip(spans,reference)):
                        observed,why=paired.paired_word_details(lo[:,a:b],hi[:,a:b],'adena')
                        if observed!=word:
                            audit.append(dict(position=i,expected=word,observed=observed,reason=why,
                                gap=audit_pair(lo[:,a:b],hi[:,a:b],'adena',word,paired.profile_index)))
            details.append(dict(source=source,expected=expected,
                                candidate=None if candidate is None else candidate[1][1],
                                reason=reason,gate=gate,audit=audit))
        negatives=[]
        for source,_,row,_ in cohort:
            lo=(row[:,:,0]>=180);hi=(row[:,:,0]>=195)
            # Real source pixels, with invalid acquisition geometry.
            bad_edge=row.copy();bad_edge[0,0]=(255,255,0)
            layout=_aligned_item_layout(row,'adena')
            variants=[('blank',np.zeros_like(row)),('edge',bad_edge)]
            if layout is not None:
                _,_,spans=layout
                # Remove the full recipient word; leave all other positions.
                cropped=row.copy();a,b=spans[0];cropped[:,a:b]=0
                variants.append(('recipient_missing',cropped))
                # Leave only the verified numeric field; no context/recipient.
                if len(spans)>=5:
                    a,b=spans[3];amount=np.zeros_like(row);amount[:,a:b]=row[:,a:b]
                    variants.append(('amount_only',amount))
            for variant,invalid in variants:
                candidate,reason=paired_personal_stack_details(invalid,'adena')
                negatives.append(dict(source=source,variant=variant,accepted=candidate is not None))
        return dict(details=details,complete=sum(r['candidate'] is not None for r in details),
                    gates=dict(Counter(r['gate'] for r in details)),
                    controls=len(negatives),false_accepts=[r for r in negatives if r['accepted']])

    paired._paired_packed.cache_clear()
    try:
        baseline=evaluate()
        paired._paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=lookup):
            expanded=evaluate()
    finally:paired._paired_packed.cache_clear()
    return dict(scope=__doc__.strip(),cases=len(cohort),index_changes=stats,baseline=baseline,expanded=expanded)


if __name__=='__main__':
    import json
    print(json.dumps(run_expansion(),indent=2))
