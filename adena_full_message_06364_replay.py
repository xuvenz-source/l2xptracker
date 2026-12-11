"""Offline strict complete Adena-message comparison for numeric overlays.

No live acceptance changes, OCR votes, dictionary substitutions or expected
amounts enter this reader. Numeric coverage alone cannot verify a reward.
"""
import numpy as np
from paired_reward_glyphs import _reward_geometry
from paired_glyphs import paired_word_details
from adena_digits_1053 import decode
from adena_digits_06364_replay import candidate
from numeric_pair_audit import compare


def inspect(row):
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:
        return dict(reason='geometry')
    layout,reason=_reward_geometry(row,'adena')
    if layout is None:return dict(reason=reason)
    low,high,spans=layout
    words={}
    for i in (0,1,2,4):
        a,b=spans[i]
        words[i]=paired_word_details(low[:,a:b],high[:,a:b],'adena')
    context=tuple(words[i][0] for i in (0,1,2,4))
    a,b=spans[3];lo,hi=low[:,a:b],high[:,a:b]
    original,why=paired_word_details(lo,hi,'adena',max_gap=4)
    modes=dict(baseline=decode(lo,hi),eight_overlay=candidate(lo,hi),
               all_digits=candidate(lo,hi,all_digits=True))
    valid_context=context in (('You','have','obtained','Adena.'),
                              ('You','have','earned','Adena.'))
    full={}
    for mode,(value,reason) in modes.items():
        if not valid_context:full[mode]=(None,'context_unverified')
        elif value is None:full[mode]=(None,reason)
        elif original is not None and original!=str(value):
            full[mode]=(None,'original_numeric_conflict')
        else:full[mode]=(value,'candidate')
    return dict(reason='inspected',context_verified=valid_context,
                context_reasons=[words[i][1] for i in (0,1,2,4)],
                original_numeric_reason=why,fields=modes,full=full,
                numeric_audit=compare(lo,hi))
