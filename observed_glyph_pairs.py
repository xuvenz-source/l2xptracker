"""Strict same-capture glyph-pair research decoder.

An independently known low and high shape do not constitute a witnessed
pair. This layer requires a recorded pair at every group boundary AND
checks for competing labels in the existing threshold-specific corpus.
No live reward authority, no cross-colour reuse, no generated glyphs.
"""
from functools import lru_cache
from types import MappingProxyType
import numpy as np
from glyph_core import pad_packed,unpack_mask,column_spans
from immutable_glyph_index import frozen_index
from paired_glyphs import THRESHOLDS,profile_index,decode_observed_masks
from observed_glyph_data_06356 import RECORDS,TEMPORAL_RECORDS


def _shape(raw,h,w,*,allow_weak_edges=False):
    if not isinstance(raw,str) or len(raw)!=2*((h*w+7)//8):
        raise ValueError('Incorrect glyph byte count')
    bits=bytes.fromhex(raw)
    if len(bits)!=(h*w+7)//8:raise ValueError('Incorrect glyph byte count')
    if h*w%8 and bits[-1]&((1<<(8-h*w%8))-1):
        raise ValueError('Nonzero unused glyph bits')
    mask=unpack_mask(bits,h,w)
    if not mask.any() or (not allow_weak_edges and (not mask[:,0].any() or not mask[:,-1].any())):
        raise ValueError('Unbounded glyph ink')
    return mask


def build_pair_index(records,height,*,allow_baseline_padding=False,allow_weak_high_edges=False):
    """Validate all records, retain conflicts, and detach immutable indexes.

    9-to-12 bottom padding is allowed only for the explicitly calibrated
    chat baseline. Target profiles must never request that normalization.
    """
    low={};high={};pairs={}
    if type(height) is not int or height not in (8,9,10,12):
        raise ValueError('Unsupported glyph height')
    if allow_weak_high_edges and (height!=8 or allow_baseline_padding):
        raise ValueError("Weak high edges are restricted to exact 8px research")
    for label,h,w,lo,hi in records:
        if (not isinstance(label,str) or not 1<=len(label)<=16
                or type(h) is not int or h not in (8,9,10,12)
                or type(w) is not int or not 1<=w<=128):
            raise ValueError('Invalid glyph record')
        a,b=_shape(lo,h,w),_shape(hi,h,w,allow_weak_edges=allow_weak_high_edges and h==8)
        if np.any(b & ~a):raise ValueError('Non-nested glyph pair')
        if h!=height and not (allow_baseline_padding and h==9 and height==12):
            continue
        # Reuse the exact legacy baseline-packing rule only after strict
        # validation; never pad an 8/10px target profile into another.
        packed=[]
        for raw,index in ((lo,low),(hi,high)):
            key=pad_packed(bytes.fromhex(raw),h,w,height)
            index.setdefault(w,{}).setdefault(key,set()).add(label)
            packed.append(key)
        pairs.setdefault(w,{}).setdefault(tuple(packed),set()).add(label)
    witness=MappingProxyType({w:MappingProxyType({pair:frozenset(labels)
                    for pair,labels in values.items()}) for w,values in pairs.items()})
    return frozen_index({},low,preserve_existing=False),frozen_index({},high,preserve_existing=False),witness


@lru_cache(maxsize=8)
def observed_index(profile,height,temporal=False):
    if profile not in RECORDS or height not in (9,12):
        raise ValueError('Unsupported observed chat profile')
    records=(*RECORDS[profile],*TEMPORAL_RECORDS[profile]) if temporal else RECORDS[profile]
    lo,hi,pairs=build_pair_index(records,height,allow_baseline_padding=True)
    t1,t2=THRESHOLDS[profile]
    # The observed corpus restricts matches; the older independent
    # threshold corpus still has veto authority over conflicting labels.
    a=frozen_index(profile_index(profile,t1,height),lo,preserve_existing=False)
    b=frozen_index(profile_index(profile,t2,height),hi,preserve_existing=False)
    return a,b,pairs


def observed_word(low,high,profile,*,temporal=False):
    if profile not in RECORDS:return None,'unsupported_profile'
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
            or low.shape!=high.shape or low.shape[0] not in (9,12)
            or not 1<=low.shape[1]<=128):
        return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    a,b,pairs=observed_index(profile,low.shape[0],temporal)
    t1,t2=THRESHOLDS[profile]
    def lookup(p,t,h):
        return a if t==t1 else b if t==t2 else {}
    return decode_observed_masks(low,high,profile,3,lookup,pairs)


def row_layout(row,profile):
    """Exact existing observed-chat layout, independent of word decoding."""
    if (profile not in RECORDS or not isinstance(row,np.ndarray)
            or row.dtype!=np.uint8 or row.ndim!=3 or row.shape[2]!=3
            or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048):
        return None,'geometry'
    from chat_native import colour_mask
    masks=[colour_mask(row,'shot' if profile=='consumable' else profile,t)
           for t in THRESHOLDS[profile]]
    heights=[];layouts=[]
    for mask in masks:
        if mask[0].any() or mask[:,0].any() or mask[:,-1].any():
            return None,'edge_pixels'
        ys=np.flatnonzero(mask.any(1))
        if not len(ys):return None,'empty'
        heights.append((int(ys[0]),int(ys[-1])+1))
        layouts.append(column_spans(np.flatnonzero(mask.any(0)),4))
    if heights[0]!=heights[1] or heights[0][1]-heights[0][0] not in (9,12):
        return None,'glyph_height'
    if layouts[0]!=layouts[1] or not 1<=len(layouts[0])<=20:
        return None,'word_bounds'
    if any(not 4<=b-c<=9 for (_,c),(b,_) in zip(layouts[0],layouts[0][1:])):
        return None,'word_spacing'
    top,bottom=heights[0]
    return (masks[0][top:bottom],masks[1][top:bottom],layouts[0],bottom==row.shape[0]),'inspected'


def inspect_row(row,profile,*,temporal=False,coverage=None,sample_id=None):
    """Complete offline word sequence; optional exact-run research report."""
    layout,reason=row_layout(row,profile)
    if layout is None:
        if coverage is not None:coverage.reject(profile,reason)
        return dict(status=reason,words=[],candidate=None)
    low,high,spans,bottom_edge=layout
    words=[]
    for a,b in spans:
        lo,hi=low[:,a:b],high[:,a:b]
        value,reason=observed_word(lo,hi,profile,temporal=temporal)
        words.append(dict(candidate=value,reason=reason,width=b-a))
    if coverage is not None:
        coverage.inspect((low,high,spans),profile,words,sample_id=sample_id,temporal=temporal)
    candidate=' '.join(w['candidate'] for w in words) if all(w['candidate'] is not None for w in words) else None
    return dict(status='inspected',words=words,candidate=candidate,bottom_edge=bottom_edge,
                scope='Exact observed glyph pairs only; no live reward authorization.')
