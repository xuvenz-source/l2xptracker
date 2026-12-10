"""Stricter native glyph verification, deliberately comparison-only.

Unlike the pooled reader, every matched character/group must have exact
evidence in the observed colour and threshold and share its boundaries
across both masks. Reject multiple segmentation paths even if their
spellings are identical. No inferred pixels, tolerances or text aliases.
"""
from functools import lru_cache

import numpy as np

from chat_glyphs import inventory
from glyph_core import add_variants,memoized_paths,next_ink_columns,unpack_mask,segment_end_columns
from immutable_glyph_index import frozen_index

THRESHOLDS={'item': (230,250), 'adena': (180,195), 'consumable': (230,250), 'xp': (235,245)}


@lru_cache(maxsize=16)
def profile_index(profile,threshold,height):
    index={}
    add_variants(index,inventory().get(profile,{}).get(str(threshold),{}),height)
    if profile=='adena' and threshold in THRESHOLDS['adena'] and height in (9,12):
        # Exact V in Varnish: 0.63.46 09:13 row 02 and 10:05 row 04.
        # Identical low/high shape, independently recorded in both exports.
        # Keep this yellow-only; do not introduce it into the pooled index.
        # Retain every existing competing label rather than overriding it.
        add_yellow_variants(index,height,threshold)
    return frozen_index({},index,preserve_existing=False)


def add_yellow_variants(index,height,threshold):
    additions={}
    labels={'V':((9,7,'82851222450a0c10'),)}
    # Two distinct full captures (10:05 rows 02/05) contain the
    # same Ore suffix. Its low O already verifies; the new upper
    # threshold shape differs from the earlier verified 4 Iron Ore.
    # These are targeted observations, not independent held-out glyphs.
    if threshold==195:labels['O']=((9,8,'3c428181818180423c'),)
    add_variants(additions,labels,height)
    for width,shapes in additions.items():
        for bits,labels in shapes.items():
            existing=index.get(width,{}).get(bits,set())
            if not existing or existing==labels:
                index.setdefault(width,{}).setdefault(bits,set()).update(labels)


def nested_word_masks(low,high):
    """Shared exact word geometry, without assigning a recognition policy."""
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if low.ndim!=2 or low.shape!=high.shape:return None,'geometry'
    h,w=low.shape
    if h not in (9,12) or not 1<=w<=128:return None,'geometry'
    if low is not high and np.any(high & ~low):return None,'non_nested'
    return (low,high),None


def matching_labels(low,high,start,stop,a,b,*,observed=None):
    """Independent threshold lookups; share packing only for identical arrays.

    A disjoint label pair must remain visible to partial-anchor validation.
    Full segmentation and anchor search intentionally apply different rules.
    """
    return _matching_segment(low,high,start,stop,a,b,observed=observed)


def _matching_segment(low,high,start,stop,a,b,*,observed=None,cache=None):
    """Word-local packed lookup; cache may be shared by the two veto searches.

    The caller must keep both arrays and threshold indexes fixed. A cached
    independent match does not bypass observed-pair verification.
    """
    boundary=(start,stop)
    if cache is not None and boundary in cache:
        result=cache[boundary]
    else:
        key=np.packbits(low[:,start:stop]).tobytes()
        one=a.get(key)
        result=None
        if one:
            high_key=key if low is high else np.packbits(high[:,start:stop]).tobytes()
            two=b.get(high_key)
            if two:result=(key,high_key,one,two)
        if cache is not None:cache[boundary]=result
    if result is None:return None
    key,high_key,one,two=result
    if observed is not None:
        witnesses=observed.get((key,high_key),())
        if not any(label in one and label in two for label in witnesses):return None
    return one,two


def common_label(one,two):
    """Return deterministic common label and ambiguity, without a singleton set copy.

    A known conflict remains ambiguous even when just one label overlaps.
    Disjoint known labels remain distinct from viable ambiguous paths.
    """
    if len(one)==1:
        label=next(iter(one))
        return (label,len(two)!=1) if label in two else None
    if len(two)==1:
        label=next(iter(two))
        return (label,True) if label in one else None
    common=one & two
    return (min(common),True) if common else None


def paired_word(low,high,profile):
    """One exact common segmentation, or None. Both masks are consumed."""
    return paired_word_details(low,high,profile)[0]


def paired_word_details(low,high,profile,*,max_gap=3):
    """Return (word or None, fixed reason), with no extra segmentation.

    Reasons describe verification conditions, not the identity of a glyph
    or the correctness of a candidate. Never export pixel masks or text.
    """
    if profile not in THRESHOLDS:
        return None,'unsupported_profile'
    # Four blank columns are witnessed inside Small numeric fields only.
    # The caller must validate numeric grammar; ordinary words stay at 3.
    if type(max_gap) is not int or max_gap not in (3,4):
        return None,'geometry'
    masks,reason=nested_word_masks(low,high)
    if masks is None:return None,reason
    low,high=masks;h,w=low.shape
    bits=np.packbits(low).tobytes()
    args=(profile,h,w,bits,bits if low is high else np.packbits(high).tobytes())
    return _paired_packed(*args) if max_gap==3 else _paired_packed(*args,max_gap)


@lru_cache(maxsize=2048)
def _paired_packed(profile,h,w,low_bits,high_bits,max_gap=3):
    return _decode_with_index(profile,h,w,low_bits,high_bits,max_gap,profile_index)


def unpack_word_pair(h,w,low_bits,high_bits):
    """Decode packed word masks once, reusing the array for identical input."""
    low=unpack_mask(low_bits,h,w)
    high=low if low_bits==high_bits else unpack_mask(high_bits,h,w)
    return low,high


def _decode_with_index(profile,h,w,low_bits,high_bits,max_gap,lookup):
    """Same strict segmentation, with an explicit immutable index provider."""
    low,high=unpack_word_pair(h,w,low_bits,high_bits)
    return decode_masks_with_index(low,high,profile,max_gap,lookup)


def _paired_search_context(low,high,profile,lookup,thresholds,weak_edges):
    """Prepare one exact geometry/index snapshot for both path searches."""
    h,w=low.shape
    ink=low.any(0);strong=ink if low is high else high.any(0)
    if not (ink[0] and ink[-1] and (weak_edges or (strong[0] and strong[-1]))):return None
    t1,t2=THRESHOLDS[profile] if thresholds is None else thresholds
    a=lookup(profile,t1,h);b=lookup(profile,t2,h)
    widths=tuple(sorted(a.keys() & b.keys()))
    # Every group boundary is constrained by the same lower-mask gap.
    # A joined glyph may contain interior blank columns, but a stop must
    # consume the last ink column of a run.
    ends=segment_end_columns(ink,None if weak_edges else strong)
    return (ink,strong,a,b,widths,ends,next_ink_columns(ink))


def decode_masks_with_index(low,high,profile,max_gap,lookup,*,thresholds=None,observed_pairs=None,_segment_cache=None,_weak_edges=False):
    """Strict search on already unpacked, validated exact word masks.

    Optional same-capture pair indexes further restrict admissible paths.
    Default callers retain independent per-threshold matching semantics.
    """
    context=_paired_search_context(low,high,profile,lookup,thresholds,_weak_edges)
    if context is None:return None,'boundary'
    return _search_prepared(low,high,max_gap,context,observed_pairs,_segment_cache,_weak_edges)


def _search_prepared(low,high,max_gap,context,observed_pairs,_segment_cache,_weak_edges):
    ink,strong,a,b,widths,ends,following=context
    w=len(ink)
    if observed_pairs is not None:widths=tuple(width for width in widths if width in observed_pairs)

    def paths(recurse,start):
        if start==w:return ('',)
        if not _weak_edges and not strong[start]:return ()
        found=[]
        for width in widths:
            stop=start+width
            if stop>w:
                break
            if not ends[stop-1]:continue
            # The same invalid gap rejects every label of this width.
            # Check it before packing a glyph or consulting either index.
            nxt=following[stop]
            if stop<w and not 1<=nxt-stop<=max_gap:continue
            if _segment_cache is None:
                labels=(matching_labels(low,high,start,stop,a[width],b[width]) if observed_pairs is None else
                        matching_labels(low,high,start,stop,a[width],b[width],observed=observed_pairs[width]))
            else:
                labels=_matching_segment(low,high,start,stop,a[width],b[width],
                                         observed=None if observed_pairs is None else observed_pairs[width],
                                         cache=_segment_cache)
            if labels is None:continue
            one,two=labels
            matched=common_label(one,two)
            if matched is None:continue
            # A viable ambiguous alternative must invalidate a competing
            # clean segmentation too, not disappear from the search.
            label,ambiguous=matched
            for tail in recurse(recurse,nxt):
                # Keep one entry per segmentation, not per spelling.
                # Boundary tuples are unnecessary once the valid tail is
                # found; duplicate spellings still represent ambiguity.
                path=label+tail
                if ambiguous:return (path,path)
                found.append(path)
                if len(found)>1:return tuple(found)
        return tuple(found)
    result=memoized_paths(paths,0)
    if not result:return None,'no_common_segmentation'
    if len(result)!=1:return None,'ambiguous_segmentation'
    return result[0],'verified'


def decode_observed_masks(low,high,profile,max_gap,lookup,observed_pairs,*,thresholds=None,weak_edges=False):
    """Witnessed exact path plus full threshold-specific ambiguity veto.

    Restricting the search to observed pairs cannot hide an alternative
    complete path present in the independently indexed shapes. This
    offline policy is shared by chat and target research.
    """
    # Both searches use the same immutable indexes and word pixels. Cache
    # successful and failed independent segment lookups only for this call.
    if weak_edges and (profile!='target' or low.shape[0]!=8 or thresholds!=(160,190)):
        return None,'unsupported_weak_edges'
    context=_paired_search_context(low,high,profile,lookup,thresholds,weak_edges)
    if context is None:return None,'boundary'
    cache={}
    value,reason=_search_prepared(low,high,max_gap,context,observed_pairs,cache,weak_edges)
    if value is None:return value,reason
    broad,why=_search_prepared(low,high,max_gap,context,None,cache,weak_edges)
    if broad!=value or why!='verified':return None,'independent_path_conflict'
    return value,reason


def _anchor_context(low,high,profile):
    """Validate shared geometry once for both directions of anchor search."""
    if profile not in THRESHOLDS:return None
    masks,_=nested_word_masks(low,high)
    if masks is None:return None
    low,high=masks;h,w=low.shape
    ink=low.any(0);strong=ink if low is high else high.any(0)
    if not (ink[0] and ink[-1] and strong[0] and strong[-1]):
        return None
    t1,t2=THRESHOLDS[profile]
    a=profile_index(profile,t1,h);b=profile_index(profile,t2,h)
    widths=sorted(a.keys() & b.keys())
    return low,high,ink,strong,a,b,widths


def _partial_word_anchor(low,high,profile,*,reverse=False,terminal=False,digits=False):
    """Return anchored letters and the boundary of the remaining ink."""
    context=_anchor_context(low,high,profile)
    if context is None:return None
    return _search_anchor(context,reverse=reverse,terminal=terminal,digits=digits)


def _search_anchor(context,*,reverse=False,terminal=False,digits=False):
    low,high,ink,strong,a,b,widths=context
    w=low.shape[1]
    following=next_ink_columns(ink[::-1] if reverse else ink)
    cursor=w if reverse else 0
    letters='';first=True
    while (cursor>0 if reverse else cursor<w):
        options=[]
        for width in widths:
            start,stop=(cursor-width,cursor) if reverse else (cursor,cursor+width)
            if start<0 or stop>w:break
            if not strong[start] or not strong[stop-1]:continue
            if reverse:
                if start and ink[start-1]:continue
                nxt=w-following[w-start]
                if start and not 1<=start-nxt<=3:continue
            else:
                if stop<w and ink[stop]:continue
                nxt=following[stop]
                if stop<w and not 1<=nxt-stop<=3:continue
            labels=matching_labels(low,high,start,stop,a[width],b[width])
            if labels is None:continue
            one,two=labels
            # Even disjoint known labels are conflicting evidence, not an
            # unknown width that can be silently bypassed by a short anchor.
            if len(one)!=1 or one!=two:return None
            options.append((nxt,next(iter(one))))
        if len(options)>1:return None
        if not options:break
        nxt,label=options[0]
        if first and reverse and terminal:
            # The final period must itself be verified, including joined
            # letter/period variants. Do not silently trim unknown ink.
            if not label.endswith('.'):return None
            label=label[:-1]
        elif not label:return None
        if label and (not label.isascii() or not (label.isdigit() if digits else label.isalpha())):return None
        letters=label+letters if reverse else letters+label
        cursor=nxt
        first=False
    remaining=cursor>0 if reverse else cursor<w
    return (letters,cursor) if remaining and len(letters)>=(1 if digits else 2) else None


def partial_word_prefix(low,high,profile):
    """Exact anchored character groups before unreadable ink."""
    result=_partial_word_anchor(low,high,profile)
    return result[0] if result is not None else None


def partial_word_suffix(low,high,profile,*,terminal=False):
    """Exact anchored character groups after unreadable ink."""
    result=_partial_word_anchor(low,high,profile,reverse=True,terminal=terminal)
    return result[0] if result is not None else None


def partial_word_pattern(low,high,profile,*,terminal=False,digits=False):
    """Return prefix?suffix with at least one genuinely unreadable region.

    Independent anchors must not overlap or touch. The question mark is
    an unknown span, not one character, and cannot authorize a spelling.
    """
    context=_anchor_context(low,high,profile)
    if context is None:return None
    left=_search_anchor(context,digits=digits)
    right=_search_anchor(context,reverse=True,terminal=terminal,digits=digits)
    if left is not None and right is not None:
        if left[1]>=right[1] or not np.asarray(low)[:,left[1]:right[1]].any():
            return None
        return left[0]+'?'+right[0]
    if left is not None:return left[0]+'?'
    if right is not None:return '?'+right[0]
    return None


@lru_cache(maxsize=256)
def _outer_column_bits(height,width):
    size=(height*width+7)//8
    left=sum(1 << (size*8-1-y*width) for y in range(height))
    return left,left >> (width-1)


def packed_edge_columns(packed,height,width):
    """Return outer-column presence and the original packed integer.

    Fast path for exact-sized row-major masks. Keep the old unpack/count
    semantics for unusual research inputs (including truncated or padded
    byte strings); this helper is not a validator or a recognition rule.
    """
    bits=int.from_bytes(packed,'big')
    size=(height*width+7)//8
    if len(packed)!=size:
        mask=np.unpackbits(np.frombuffer(packed,np.uint8),count=height*width).reshape(height,width)
        return bool(mask[:,0].any() and mask[:,-1].any()),bits
    left,right=_outer_column_bits(height,width)
    return bool(bits & left and bits & right),bits


def compatible_geometry(low_index,high_index,height):
    """Static isolated-label compatibility, not observed pair provenance.

    Both normalized shapes must have one identical label, the same width,
    ink at both outer columns and a high mask nested within the low mask.
    This deliberately does not claim unique full-word segmentation.
    """
    def collect(index):
        by_label={}
        for width,bucket in index.items():
            if not 1<=width<=128:continue
            for packed,labels in bucket.items():
                if len(labels)!=1:continue
                bounded,bits=packed_edge_columns(packed,height,width)
                if not bounded:continue
                label=next(iter(labels))
                by_label.setdefault(label,{}).setdefault(width,[]).append(bits)
        return by_label
    low=collect(low_index);high=collect(high_index)
    common=low.keys() & high.keys()
    compatible=[]
    for label in sorted(common):
        a,b=low[label],high[label]
        if any((hi & ~lo)==0 for w in a.keys() & b.keys() for lo in a[w] for hi in b[w]):
            compatible.append(label)
    singles=[label for label in compatible if len(label)==1]
    return dict(common_unique_single_labels=sum(len(label)==1 for label in common),
                compatible_single_labels=len(singles),single_labels=singles,
                incompatible_common_single_labels=sorted(label for label in common if len(label)==1 and label not in singles),
                compatible_joined_labels=[label for label in compatible if len(label)>1])


def geometry_coverage_summary():
    """Audit normalized corpus geometry without running the live decoder."""
    profiles=THRESHOLDS
    return dict(scope='Static possible same-label nested mask pairs at equal normalized dimensions. Cross-observation combinations are not verified captures or proof of unique word segmentation. XP remains comparison-only.',
                profiles={profile:{str(h):compatible_geometry(profile_index(profile,ts[0],h),profile_index(profile,ts[1],h),h)
                          for h in (9,12)} for profile,ts in profiles.items()})
