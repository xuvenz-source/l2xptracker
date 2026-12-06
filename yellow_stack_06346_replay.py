"""Offline full-row replay; recorded OCR strings, never fresh OCR.
Threshold reconstruction does not reproduce unrelated background pixels.
"""
from collections import Counter
from yellow_stack_06346_data import cases
from shared_item import (item_candidate_details,strict_stack_checks,
                         strict_failure_reason,shadow_stack_corroboration,
                         shadow_prefix_number_outcome,paired_personal_stack_details,
                         recover_strict_yellow_stack,strict_yellow_review_hint,yellow_stack_reader)
from item_quantity import claim


def run_replay():
    rows=[]
    for source,expected,row,reads in cases():
        candidate,reason=item_candidate_details(row,'adena')
        strict,number=strict_stack_checks(row,'adena',candidate)
        gate=shadow_stack_corroboration(candidate,strict,reads)
        paired,paired_reason=paired_personal_stack_details(row,'adena')
        paired_gate=shadow_stack_corroboration(paired,None if paired is None else paired[0],reads)
        if paired is not None and candidate is not None and paired!=candidate:paired_gate='pooled_conflict'
        # Exercise the production gate as well as its diagnostic explanation.
        # A manual hint is separate from recovery and cannot count as acceptance.
        reader=yellow_stack_reader(row)
        recovered=recover_strict_yellow_stack(row,reads,candidate,strict,_paired_for=reader)
        hint=None if recovered is not None or candidate is not None else strict_yellow_review_hint(row,reads,_paired_for=reader)
        reference=(f'You have obtained {expected[2]} {expected[1]}.',('explicit',expected))
        rows.append(dict(source=source,expected=expected,
                         candidate=None if candidate is None else candidate[1][1],
                         candidate_reason=reason,strict=strict,number=number,
                         strict_reason=None if strict else strict_failure_reason(row,'adena',candidate),
                         gate=gate,recovered=recovered,review_hint=hint,paired=None if paired is None else paired[1][1],
                         paired_reason=paired_reason,paired_gate=paired_gate,reference_text_gate=shadow_stack_corroboration(reference,reference[0],reads),
                         quantity_audit=shadow_prefix_number_outcome(reference,reads)))
    return dict(scope=__doc__.strip(),cases=len(rows),
                native_candidates=sum(r['candidate'] is not None for r in rows),
                complete_strict=sum(r['strict'] is not None for r in rows),
                production_recoveries=sum(r['recovered'] is not None for r in rows),
                manual_hints=sum(r['review_hint'] is not None for r in rows),
                paired_candidates=sum(r['paired'] is not None for r in rows),
                paired_gates=dict(Counter(r['paired_gate'] for r in rows)),
                gates=dict(Counter(r['gate'] for r in rows)),
                text_only_reference_gates=dict(Counter(r['reference_text_gate'] for r in rows)),
                details=rows)


if __name__=='__main__':
    import json
    print(json.dumps(run_replay(),indent=2))
