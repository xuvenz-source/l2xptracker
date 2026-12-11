"""Offline exact numeric failure diagnosis; never a candidate or training path.

Use the same three indexes as the decoder. Distinguish incomplete isolated
shape coverage, missing observed pairs, and complete independent spellings.
An isolated run can span joined characters, so it is not a verified digit.
"""
import numpy as np
from glyph_core import distinct_spellings
from adena_digits_1053 import index
from adena_digits_06364_replay import overlay,full_training_overlay


def _state(labels):
    return 'missing' if not labels else 'unique' if len(labels)==1 else 'ambiguous'


def audit(low,high,indexes):
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
            or low.shape!=high.shape or low.shape[0]!=9 or not 1<=low.shape[1]<=70
            or np.any(high&~low)):
        return dict(reason='geometry',runs=[])
    ink=low.any(0);strong=high.any(0)
    if not (ink[0] and ink[-1] and strong[0] and strong[-1]):
        return dict(reason='boundary',runs=[])
    a,b,pairs=indexes
    lo=distinct_spellings(low,a,ordered_widths=True,max_gap=4)
    hi=distinct_spellings(high,b,ordered_widths=True,max_gap=4)
    # No expected amount participates. Do not choose one threshold's
    # spelling even if the other lacks coverage.
    relation=('agree' if lo==hi else 'conflict') if len(lo)==len(hi)==1 else 'not_comparable'
    starts=np.flatnonzero(ink&~np.r_[False,ink[:-1]])
    stops=np.flatnonzero(ink&~np.r_[ink[1:],False])+1
    runs=[]
    for start,stop in zip(starts,stops):
        start,stop=int(start),int(stop)
        w=stop-start
        x,y=(np.packbits(m[:,start:stop]).tobytes() for m in (low,high))
        one=a.get(w,{}).get(x,())
        two=b.get(w,{}).get(y,())
        pair=pairs.get(w,{}).get((x,y),())
        if not (strong[start] and strong[stop-1]):state='threshold_boundary'
        elif not one or not two:state='missing_shape'
        elif len(one)!=1 or len(two)!=1:state='ambiguous_shape'
        elif set(one)!=set(two):state='conflicting_shape'
        elif not pair:state='missing_pair'
        elif set(pair)!=set(one):state='conflicting_pair'
        else:state='witnessed'
        runs.append(dict(start=start,stop=stop,state=state,low=_state(one),
                         high=_state(two),pair=_state(pair)))
    return dict(reason='compared',low=_state(lo),high=_state(hi),relation=relation,runs=runs)


def compare(low,high):
    return {mode:audit(low,high,provider()) for mode,provider in (
        ('baseline',index),('eight_overlay',overlay),('all_digits',full_training_overlay))}
