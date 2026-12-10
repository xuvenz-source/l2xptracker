"""Exact native compact-frame HP/MP digits, with no learned or fuzzy matches.

The shared status-font digits and the observed slash are binary masks at
two native luminance thresholds. A complete pair must agree at both
thresholds, fit the native baseline and agree with the measured bar fill.
"""
import re
from functools import lru_cache
import numpy as np
from PIL import Image
from glyph_core import column_spans,unpack_mask
from font_library import EXTRA,mask_string as signature,vital_lookup

LOOKUP={threshold:vital_lookup(threshold) for threshold in (140,175)}

def decode(mask,threshold,lookup=None,*,_unknown_for=None):
    if mask.ndim!=2 or min(mask.shape)<3 or mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
    xs=np.flatnonzero(mask.any(0))
    if not len(xs):return None
    groups=column_spans(xs,1)
    if not 3<=len(groups)<=15:return None
    if abs((int(xs[0])+int(xs[-1]))/2-(mask.shape[1]-1)/2)>12:return None
    glyphs=[]
    for left,right in groups:
        part=mask[:,left:right];ys=np.flatnonzero(part.any(1))
        if not len(ys):return None
        top,bottom=int(ys[0]),int(ys[-1])+1
        char=(LOOKUP[threshold] if lookup is None else lookup).get(signature(part[top:bottom]))
        if char is None:
            if _unknown_for is None:return None
            witness=_unknown_for(left,right,top,bottom)
            if witness is None:return None
            char,top,bottom=witness
        glyphs.append((char,left,right,top,bottom))
    text=''.join(g[0] for g in glyphs)
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,6})/[1-9][0-9]{0,6}',text):return None
    tops={g[3] for g in glyphs if g[0]!='/'}
    if len(tops)!=1:return None
    top=next(iter(tops))
    for char,_,_,t,b in glyphs:
        expected=(top+1,top+7) if char=='/' and threshold==175 else (top,top+8)
        if (t,b)!=expected:return None
    for a,b in zip(glyphs,glyphs[1:]):
        gap=b[1]-a[2]
        distance=(b[1]+b[2]-a[1]-a[2])/2
        if not 1<=gap<=9 or not 5<=distance<=11:return None
    current,maximum=map(int,text.split('/'))
    return (current,maximum) if current<=maximum else None

def recognise_vital_pair(bar,fraction,tables=None,*,gray=None,_exact_for=None,_mask_for=None):
    """Return exact current/max or abstain; accepts only native-size pixels."""
    if fraction is None or not 0<=fraction<=1:return None
    if bar.ndim!=3 or bar.shape[2]!=3 or not 10<=bar.shape[0]<=16 or bar.shape[1]<40:return None
    w=bar.shape[1]
    if gray is None:
        crop=bar[:,max(0,w//2-50):min(w,w//2+50)]
        gray=np.asarray(Image.fromarray(crop).convert('L'))
    elif gray.shape!=(bar.shape[0],min(w,100)):return None
    return recognise_vital_gray(gray,fraction,tables,_exact_for=_exact_for,_mask_for=_mask_for)

@lru_cache(maxsize=128)
def _native_mask_pair(h,w,low_bits,high_bits):
    """Decode immutable verified masks; fill compatibility is checked by caller."""
    def unpack(bits):
        return unpack_mask(bits,h,w)
    low_mask=unpack(low_bits)
    low=decode(low_mask,140)
    if low is None:return None
    # Identical input still needs the separate threshold-specific table
    # and slash geometry, but no duplicate unpack allocation.
    high=decode(low_mask if low_bits==high_bits else unpack(high_bits),175)
    return low if high==low else None

def luminance_mask_reader(gray):
    """Exact native luminance masks shared by separate verification tables.

    Never share with OCR's neutral-colour masks: PIL L and OCR's
    integer luminance are intentionally different preprocessing policies.
    """
    cache={}
    def read(threshold):
        if threshold not in (140,175):raise ValueError('Unsupported native vital threshold')
        if threshold not in cache:cache[threshold]=gray>=threshold
        return cache[threshold]
    return read


def exact_native_pair(gray,*,_mask_for=None):
    """Geometry-checked two-threshold agreement, without fill authority.

    For diagnostics and retry scheduling only. Display decisions must still
    pass recognise_vital_gray and its independent fill check.
    """
    if gray.ndim!=2 or gray.dtype!=np.uint8 or not 10<=gray.shape[0]<=16 or not 40<=gray.shape[1]<=100:return None
    h,w=gray.shape
    mask_for=luminance_mask_reader(gray) if _mask_for is None else _mask_for
    return _native_mask_pair(h,w,np.packbits(mask_for(140)).tobytes(),np.packbits(mask_for(175)).tobytes())


def exact_pair_reader(gray,*,_mask_for=None):
    """One lazy geometry-only decode for a single immutable luminance crop.

    Reuse the exact pair or an abstention, never a failed computation.
    Fill verification and provisional recognition remain separate.
    """
    ready=False
    pair=None
    def read():
        nonlocal ready,pair
        if not ready:
            pair=exact_native_pair(gray) if _mask_for is None else exact_native_pair(gray,_mask_for=_mask_for)
            ready=True
        return pair
    return read


def native_cache_summary():
    info=_native_mask_pair.cache_info()
    return dict(entries=info.currsize,capacity=info.maxsize,hits=info.hits,misses=info.misses)

def recognise_vital_gray(gray,fraction,tables=None,*,_exact_for=None,_mask_for=None):
    """Decode the exact PIL L centre crop shared by one current capture.

    The caller must supply luminance from the current RGB bar, not OCR
    masks or an earlier frame. All native shape and fill checks remain.
    """
    if fraction is None or not 0<=fraction<=1:return None
    if gray.ndim!=2 or gray.dtype!=np.uint8 or not 10<=gray.shape[0]<=16 or not 40<=gray.shape[1]<=100:return None
    if tables is None:
        pair=(exact_native_pair(gray) if _mask_for is None else exact_native_pair(gray,_mask_for=_mask_for)) if _exact_for is None else _exact_for()
    else:
        # Generated or explicitly supplied tables must not share the base cache.
        mask_for=luminance_mask_reader(gray) if _mask_for is None else _mask_for
        low=decode(mask_for(140),140,tables[140])
        if low is None:return None
        high=decode(mask_for(175),175,tables[175])
        pair=low if high==low else None
    if pair is None or abs(pair[0]/pair[1]-fraction)>.04:return None
    return pair


def native_miss_evidence(gray,fraction,*,_mask_for=None):
    """Bounded threshold-only diagnostic, never used for recognition.

    Exact foreground masks from the same native luminance input. Keep
    each threshold separate, report unknown glyph locations, and never
    infer a character from its position or the measured fill. A missing
    fill permits geometry-only diagnostic decoding, never verification.
    """
    if (gray.ndim!=2 or gray.dtype!=np.uint8 or not 1<=gray.shape[0]<=28
            or not 1<=gray.shape[1]<=100 or (fraction is not None and not 0<=fraction<=1)):
        return None
    h,w=gray.shape
    thresholds=[];pairs=[]
    mask_for=luminance_mask_reader(gray) if _mask_for is None else _mask_for
    for threshold in (140,175):
        mask=mask_for(threshold)
        unknown=[];count=0
        if mask.any():
            xs=np.flatnonzero(mask.any(0))
            for left,right in column_spans(xs,1):
                part=mask[:,left:right]
                ys=np.flatnonzero(part.any(1))
                top,bottom=int(ys[0]),int(ys[-1])+1
                count+=1
                if signature(part[top:bottom]) not in LOOKUP[threshold]:
                    unknown.append(dict(left=left,right=right,top=top,bottom=bottom))
        # The complete decoder still checks edges, alignment, slash and
        # digit baselines, spacing, numeric syntax and value bounds.
        valid_geometry=10<=h<=16 and w>=40
        edge_pixels=mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any()
        # The preceding exact glyph audit already proves these masks
        # cannot decode. Avoid re-segmenting them solely to return None.
        value=decode(mask,threshold) if valid_geometry and not edge_pixels and not unknown else None
        reason=('geometry' if not valid_geometry else
                'edge_pixels' if edge_pixels else
                'unknown_glyph' if unknown else 'verified' if value is not None else 'layout_or_syntax')
        pairs.append(value)
        thresholds.append(dict(threshold=threshold,packed_hex=np.packbits(mask).tobytes().hex(),
                               glyph_groups=count,unknown_glyphs=unknown,reason=reason,
                               decoded_pair=list(value) if value is not None else None,
                               fill_compatible=None if fraction is None else value is not None and abs(value[0]/value[1]-fraction)<=.04))
    low,high=pairs
    outcome=('both_unverified' if low is None and high is None else
             'single_threshold' if low is None or high is None else
             'threshold_conflict' if low!=high else
             'fill_unavailable' if fraction is None else
             'fill_mismatch' if abs(low[0]/low[1]-fraction)>.04 else 'verified')
    return dict(height=h,width=w,fill_fraction=None if fraction is None else float(fraction),thresholds=thresholds,
                pair_outcome=outcome)


def neutral_vital_evidence(bar,gray,fraction,*,_mask_for=None):
    """Research-only alternate exact mask comparison, not a displayed value.

    Match the existing white-digit library after excluding coloured fill
    pixels. A neutral mask is not assumed equivalent to native luminance:
    both masks must independently decode to the same fill-compatible pair.
    """
    if (getattr(bar,'ndim',None)!=3 or bar.shape[2]!=3 or bar.shape[:2]!=gray.shape
            or gray.ndim!=2 or gray.dtype!=np.uint8
            or not 10<=gray.shape[0]<=16 or not 40<=gray.shape[1]<=100
            or fraction is None or not 0<=fraction<=1):
        return dict(reason='geometry')
    spread=bar.max(axis=2).astype(np.int16)-bar.min(axis=2)
    neutral=spread<=45
    mask_for=luminance_mask_reader(gray) if _mask_for is None else _mask_for
    masks=tuple(mask_for(t)&neutral for t in (140,175))
    low,high=(decode(mask,t) for mask,t in zip(masks,(140,175)))
    reason=('missing' if low is None or high is None else
            'conflict' if low!=high else
            'fill_mismatch' if abs(low[0]/low[1]-fraction)>.04 else 'candidate')
    return dict(reason=reason,thresholds=[dict(threshold=t,packed_hex=np.packbits(mask).tobytes().hex())
                    for t,mask in zip((140,175),masks)],
                candidate=list(low) if reason=='candidate' else None)
