"""Exact aligned HP glyph witness shared by offline replay and provisional HUD.

No replay readers, archive I/O, generated masks or missing-fill authority.
"""
import numpy as np
from vital_digits import decode
from font_library import mask_string
from vitals import compatible_pair

LOW='01110/10001/00001/00110/00001/00001/10001/01110'
HIGH='00000/10001/00001/00010/00001/00001/10001/01110'


def compare(low,high,fraction=None):
    """Both full decodes, with one recorded aligned exception for unknown ink."""
    def result(base,candidate,why,used=0):
        return dict(baseline=base,candidate=candidate,reason=why,witnesses=used,
                    baseline_compatible=compatible_pair(base,fraction),
                    candidate_compatible=compatible_pair(candidate,fraction))
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or not 10<=low.shape[0]<=16 or not 40<=low.shape[1]<=100):
        return result(None,None,'geometry')
    if np.any(high & ~low):return result(None,None,'non_nested')
    first=decode(low,140)
    if first is None:return result(None,None,'low_unverified')
    second=decode(high,175)
    if second is not None:
        return result(first if first==second else None,first if first==second else None,
                      'baseline' if first==second else 'threshold_conflict')
    used=0
    def witness(left,right,top,bottom):
        nonlocal used
        if right-left!=5 or bottom-top!=7 or top<2:return None
        if (mask_string(low[top-1:bottom,left:right])!=LOW or
                mask_string(high[top-1:bottom,left:right])!=HIGH):return None
        # Preserve exact isolated lower bounds too, not just a subrectangle.
        if low[:top-1,left:right].any() or low[bottom:,left:right].any():return None
        if low[:,left-1].any() or low[:,right].any():return None
        used+=1
        return '3',top-1,bottom
    candidate=decode(high,175,_unknown_for=witness)
    if candidate is None or candidate!=first or used!=1:
        return result(None,None,'pair_unverified')
    return result(None,candidate,'observed_pair',used)



def provisional_hp_pair(kind,mask_for,fraction):
    """HP only, existing production fill only; never authorize a cache entry."""
    if kind!='hp' or fraction is None or not 0<=fraction<=1:return None
    result=compare(mask_for(140),mask_for(175),fraction)
    if result['reason']=='observed_pair' and result['candidate_compatible']:
        return result['candidate']
    return None
