"""Non-authorizing green leading-stack shadow, separate quantity and full outcomes."""
import re
import numpy as np
from item_quantity import requires_verification
from native_item_shadow import MODES,REASONS,outcome
from native_stack_composition import inspect_stack
from historical_item_composition import indexes
from paired_glyphs import paired_word_details
from shared_item import _item_layout_details

STACK_REASONS=REASONS|frozenset(('claim','quantity_grammar','quantity_geometry',
    'quantity_boundary','quantity_non_nested','quantity_no_common_segmentation',
    'quantity_ambiguous_segmentation','quantity_independent_path_conflict',
    'quantity_unsupported_profile','quantity_numeric_grammar'))


def eligible(kind,event,reads,pooled):
    """Schedule comparisons only; hints are not passed to the pixel reader."""
    if kind=='uncertain:item':
        return bool(pooled is not None and pooled[1][0]=='explicit'
                    and pooled[1][1][0]=='You') or requires_verification(reads)
    return bool(kind in ('line','template_line') and event is not None
                and event[0]=='item' and event[1]=='You' and event[3]>1)


def baseline_quantity(low,high):
    if low.shape[1]>70:return None,'geometry'
    text,reason=paired_word_details(low,high,'item')
    if text is None:return None,reason
    if not re.fullmatch('[1-9][0-9]{0,8}',text):return None,'quantity_grammar'
    return int(text),'verified'


def compare(row,*,_layout_for=None):
    """Two independent readers over one geometry; no reference or OCR input."""
    def reject(reason):
        return {mode:dict(candidate=None,quantity=None,reason=reason) for mode in MODES}
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:return reject('geometry')
    if _layout_for is None:
        layout,reason=_item_layout_details(row,'item')
    else:
        layout=_layout_for();reason='layout'
    if layout is None:return reject(reason)
    provider=lambda:layout
    baseline=inspect_stack(row,None,_layout_for=provider,
                           _quantity_reader=baseline_quantity,_name_reader=paired_word_details)
    composed=inspect_stack(row,lambda h:indexes('item',h,expanded=True,legacy_veto=True),
                           _layout_for=provider)
    return dict(baseline=baseline,composition=composed)


def _transition(a,b):
    return ('both_abstain' if a is None and b is None else
            'composition_only' if a is None else 'baseline_only' if b is None else
            'both_agree' if a==b else 'both_disagree')


def counters(results,accepted=None):
    """Bounded aggregate keys; never include item names or amounts."""
    prefix='native_stack_composition_'
    labels=[prefix+'cohort_'+('withheld' if accepted is None else 'accepted')]
    for mode in MODES:
        result=results[mode];reason=result['reason']
        labels.append(prefix+mode+'_full_'+outcome(result['candidate'],accepted))
        labels.append(prefix+mode+'_quantity_'+outcome(result['quantity'],None if accepted is None else accepted[2]))
        labels.append(prefix+mode+'_reason_'+(reason if reason in STACK_REASONS else 'unknown'))
    for field,key in (('full','candidate'),('quantity','quantity')):
        labels.append(prefix+field+'_transition_'+_transition(*(results[m][key] for m in MODES)))
    return tuple(labels)
