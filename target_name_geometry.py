"""Target name research: no live identity, presence, health or kill authority.

The first observed white-text profile has a 10-pixel body and word gaps
of at least four blank columns. Unknown geometries abstain. Never import
chat glyphs or infer a cut inside touching ink.
"""
import numpy as np
from glyph_core import ink_bounds,column_spans
from paired_glyphs import decode_masks_with_index
from target_tracking import target_name_mask_details,clean_target

THRESHOLDS=(160,190)

def name_layout(rgb):
    return layout_from_masks(*target_name_mask_details(rgb))


def layout_from_masks(masks,reason,*,heights=(10,)):
    """Reuse the already validated pair from target_name_mask_details."""
    if masks is None:return None,reason
    if not isinstance(masks,(tuple,list)) or len(masks)!=2:return None,'geometry'
    low,high=masks
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or not 7<=low.shape[0]<=32 or not 12<=low.shape[1]<=512):return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    if any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in masks):
        return None,'edge_pixels'
    a=ink_bounds(low);b=ink_bounds(high)
    if a is None or a!=b:return None,'threshold_bounds'
    y1,y2,x1,x2=a
    if y2-y1 not in heights:return None,'unreviewed_height'
    low=low[y1:y2,x1:x2];high=high[y1:y2,x1:x2]
    spans=[column_spans(np.flatnonzero(mask.any(0)),4) for mask in (low,high)]
    if spans[0]!=spans[1]:return None,'word_bounds'
    if not 1<=len(spans[0])<=16 or any(b-a>128 for a,b in spans[0]):return None,'word_geometry'
    if any(not 4<=b-c<=8 for (_,c),(b,_) in zip(spans[0],spans[0][1:])):return None,'word_spacing'
    return (low,high,spans[0]),'layout_verified'

def compare_name(rgb,lookup):
    """Strict exact segmentation using a target-only index supplied by caller."""
    geometry,reason=name_layout(rgb)
    if geometry is None:return None,reason
    low,high,spans=geometry
    words=[]
    for a,b in spans:
        value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'target',3,lookup,thresholds=THRESHOLDS)
        if value is None:return None,reason
        words.append(value)
    name=clean_target(' '.join(words))
    return (name,'candidate') if name is not None else (None,'grammar')

def word_candidates(rgb,lookup):
    """Offline word-level diagnostics, never a partial name acceptance path.

    Each complete word is compared independently; an unknown word does not
    suppress evidence about other words. No expected label enters decoding.
    """
    geometry,reason=name_layout(rgb)
    return _word_candidates_layout(geometry,lookup)


def _word_candidates_layout(geometry,lookup):
    if geometry is None:return []
    low,high,spans=geometry
    result=[]
    for a,b in spans:
        value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'target',3,
                                           lookup,thresholds=THRESHOLDS)
        result.append(dict(width=b-a,candidate=value,reason=reason))
    return result


def audit_name_glyphs(rgb,lookup):
    """Score isolated common column runs without guessing joined characters."""
    geometry,reason=name_layout(rgb)
    return _audit_layout(geometry,reason,lookup)


def _audit_layout(geometry,reason,lookup):
    if geometry is None:return dict(status=reason,words=[])
    low,high,spans=geometry
    words=[]
    for a,b in spans:
        lo,hi=low[:,a:b],high[:,a:b]
        runs=column_spans(np.flatnonzero(lo.any(0)),1)
        labels=[]
        for x,y in runs:
            if not hi[:,x].any() or not hi[:,y-1].any():
                labels.append(dict(width=y-x,status='boundary'));continue
            values=[lookup('target',t,lo.shape[0]).get(y-x,{}).get(np.packbits(mask[:,x:y]).tobytes(),())
                    for t,mask in zip(THRESHOLDS,(lo,hi))]
            status=('missing' if not all(values) else 'ambiguous' if any(len(v)!=1 for v in values)
                    else 'verified' if values[0]==values[1] else 'conflict')
            labels.append(dict(width=y-x,status=status))
        words.append(dict(width=b-a,runs=labels))
    return dict(status=reason,words=words)


def analyze_layout(geometry,reason,lookup):
    """One layout, one complete-word pass, separate isolated-run coverage.

    Preserve the first failing word reason of compare_name; diagnostic
    later words are still evaluated. Call only with validated name_layout.
    """
    words=_word_candidates_layout(geometry,lookup)
    coverage=_audit_layout(geometry,reason,lookup)
    if geometry is None:actual=None
    else:
        failed=next((word for word in words if word['candidate'] is None),None)
        if failed is not None:actual=None;reason=failed['reason']
        else:
            actual=clean_target(' '.join(word['candidate'] for word in words))
            reason='candidate' if actual is not None else 'grammar'
    return dict(actual=actual,reason=reason,words=words,coverage=coverage)
