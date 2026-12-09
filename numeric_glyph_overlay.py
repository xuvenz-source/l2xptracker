"""Offline yellow digit coverage experiment; never imported by the tracker.

Independent visual labels validate isolated character observations.
Only missing lower-threshold shapes are proposed; no fuzzy matches,
new high-threshold shapes, joined words, or live index mutation.
"""
from collections import defaultdict
import re
import numpy as np
from glyph_core import column_spans,distinct_spellings
from paired_glyphs import profile_index,nested_word_masks,decode_masks_with_index
from paired_reward_glyphs import _reward_geometry,PATTERNS,_numeric_position


def isolated_digit_observations(low,high,expected,low_index,high_index):
    """Return (width, packed low, label) proposals with unique upper proof.

    Blank columns must separate all digits in both thresholds. Existing
    competing or ambiguous lower labels veto the entire observation.
    Independent visual labels confirm, never select, the upper spelling.
    """
    if not isinstance(expected,str) or not re.fullmatch(r'[1-9][0-9]{0,6}',expected):
        return (), 'label'
    masks,reason=nested_word_masks(low,high)
    if masks is None:return (),reason
    low,high=masks
    if low.shape[0]!=9:return (),'height'
    spans=[column_spans(np.flatnonzero(m.any(0)),1) for m in masks]
    if spans[0]!=spans[1] or len(spans[0])!=len(expected):
        return (),'digit_bounds'
    if spans[0][0][0]!=0 or spans[0][-1][1]!=low.shape[1]:
        return (),'boundary'
    if any(not 1<=b-c<=4 for (_,c),(b,_) in zip(spans[0],spans[0][1:])):
        return (),'digit_spacing'
    proposed=[]
    for (a,b),label in zip(spans[0],expected):
        w=b-a
        lo,hi=(np.packbits(m[:,a:b]).tobytes() for m in masks)
        if high_index.get(w,{}).get(hi)!= {label}:
            return (),'upper_unverified'
        known=low_index.get(w,{}).get(lo)
        if known is not None and known!={label}:
            return (),'lower_conflict'
        if known is None:proposed.append((w,lo,label))
    # Local singleton glyphs do not exclude a competing joined shape.
    # Require the complete upper token to have exactly one spelling too.
    if distinct_spellings(high,high_index,ordered_widths=True,max_gap=4)!=(expected,):
        return (),'upper_token_ambiguous'
    return tuple(proposed),'proposed' if proposed else 'already_covered'


def collect_overlay(cases,*,base=profile_index):
    """Build only a nine-row 180-threshold copy, with per-source provenance.

    Cross-observation conflicting labels are excluded as a group.
    Cases are (source, row, visually reviewed amount). No global cache
    or live inventory is edited, even if a proposal is correct.
    """
    low_index=base('adena',180,9);high_index=base('adena',195,9)
    support=defaultdict(lambda:defaultdict(set));reviews=[]
    for source,row,amount in cases:
        geometry,reason=_reward_geometry(row,'adena')
        if geometry is None:
            reviews.append(dict(source=source,reason=reason,proposals=0));continue
        low,high,spans=geometry
        a,b=spans[3]
        proposals,reason=isolated_digit_observations(low[:,a:b],high[:,a:b],str(amount),low_index,high_index)
        reviews.append(dict(source=source,reason=reason,proposals=len(proposals)))
        for w,bits,label in proposals:support[w,bits][label].add(source)
    overlay={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in low_index.items()}
    added=[];conflicts=0
    for (w,bits),labels in sorted(support.items()):
        if len(labels)!=1:
            conflicts+=1;continue
        label,sources=next(iter(labels.items()))
        overlay.setdefault(w,{})[bits]={label}
        added.append(dict(width=w,packed_hex=bits.hex(),label=label,sources=sorted(sources)))
    return overlay,dict(reviews=reviews,added=added,conflicting_proposals=conflicts)


def compare_reward(row,overlay,*,base=profile_index):
    """Run original exact paired word segmentation and grammar with a copy.

    The overlay is scoped to lower yellow nine-row glyphs only. The
    explicit index provider avoids monkeypatching or contaminating caches.
    """
    geometry,reason=_reward_geometry(row,'adena')
    if geometry is None:return None,reason
    low,high,spans=geometry
    def lookup(profile,t,h):
        return overlay if (profile,t,h)==('adena',180,9) else base(profile,t,h)
    words=[]
    for i,(a,b) in enumerate(spans):
        numeric=_numeric_position('adena',i)
        # Only numeric tokens can consult the experimental additions.
        value,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],'adena',
                           4 if numeric else 3,lookup if numeric else base)
        if value is None:return None,('number_' if numeric else 'context_')+reason
        words.append(value)
    match=PATTERNS['adena'].fullmatch(' '.join(words))
    return (tuple(map(int,match.groups())),'candidate') if match else (None,'grammar')
