"""Frozen-app compatibility probes for the staged native recognition libraries.

Small exact training/synthetic probes, not gameplay accuracy tests.
Run only as part of experimental portable self-test, never live startup.
"""
import numpy as np
from glyph_core import unpack_mask


def verify():
    from native_item_composition import observations,name_indexes,decode_name
    from historical_item_composition import indexes
    from native_stack_composition import quantity_indexes
    from native_item_shadow import compare
    from native_stack_shadow import compare as compare_stack
    from native_shadow_summary import summarize
    from adena_digits_1149 import TRAINING,masks
    from adena_digits_1053 import decode
    from sp_grade_1149 import indexes as field_indexes
    from target_pairs_1149 import inspect
    from target_pairs_1149_followup import variant

    for profile in ('item','adena'):
        for height in (9,12):
            if not indexes(profile,height,expanded=True,legacy_veto=True)[2]:
                raise RuntimeError('Frozen historical composition index is empty')
    for height in (9,12):
        if not quantity_indexes(height)[2]:
            raise RuntimeError('Frozen stack quantity index is empty')
    for field in ('sp','grade'):
        if not field_indexes(field,True)[2]:
            raise RuntimeError('Frozen staged field index is empty')

    # Same exact recombination as the unit-test synthetic Vine probe,
    # independent of complete word or whole-line templates.
    groups={r[0]:r for _,_,r in observations('item') if len(r[0])==1}
    parts=[]
    for letter in 'Vine.':
        _,h,w,lo,hi=groups[letter]
        parts.append(tuple(unpack_mask(bytes.fromhex(v),h,w) for v in (lo,hi)))
    pair=tuple(np.concatenate([fragment for i,p in enumerate(parts)
        for fragment in ([np.zeros((9,2),bool),p[k]] if i else [p[k]])],axis=1)
        for k in (0,1))
    if decode_name(*pair,'item',name_indexes('item',9,None,False))!=('Vine.','verified'):
        raise RuntimeError('Frozen native name composition probe failed')

    amount=next(r for r in TRAINING if r[0]==26)
    if decode(*masks(amount))!=(386,'verified'):
        raise RuntimeError('Frozen Adena digit probe failed')
    if inspect(variant(968),followup=True)['candidate']!='Kadif Werewolf':
        raise RuntimeError('Frozen target variant probe failed')

    # Reconstruct only reviewed individual digits with their observed
    # 3/2-column gaps, not the full diagnostic row or OCR text.
    from observed_adena_live import RECORDS,indexes as cash_indexes,has_reviewed_run,recognise as cash_reader
    from observed_word_cache import read
    cash_parts=[]
    for digit in '138':
        _,h,w,lo,hi=next(r for r in RECORDS if r[0]==digit)
        cash_parts.append(tuple(unpack_mask(bytes.fromhex(v),h,w) for v in (lo,hi)))
    cash_pair=tuple(np.concatenate((cash_parts[0][k],np.zeros((9,3),bool),
                                    cash_parts[1][k],np.zeros((9,2),bool),
                                    cash_parts[2][k]),axis=1) for k in (0,1))
    if (not has_reviewed_run(*cash_pair)
            or read(*cash_pair,'adena',4,cash_indexes())!=('138','verified')):
        raise RuntimeError('Frozen observed Adena pair probe failed')

    blank=np.zeros((19,345,3),np.uint8)
    if cash_reader(blank) is not None:
        raise RuntimeError('Frozen observed Adena blank control failed')
    for profile in ('item','adena'):
        if any(v[0] is not None for v in compare(blank,profile).values()):
            raise RuntimeError('Frozen native singular blank control failed')
    if any(r['candidate'] is not None or r['quantity'] is not None
           for r in compare_stack(blank).values()):
        raise RuntimeError('Frozen native stack blank control failed')
    if any(r['completed'] or not r['consistent'] for r in summarize({})['profiles'].values()):
        raise RuntimeError('Frozen native diagnostic summary failed')
    return True
