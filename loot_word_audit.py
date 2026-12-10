"""Offline green-item and blue-consumable word coverage, not a reward reader.

Inspect all words independently so unknown prefixes or grade punctuation do
not hide the exact known portions of Bloody Axe Insignia or D-grade shots.
Do not use an expected item name, catalogue, or approximate glyphs.
"""
import numpy as np
from chat_native import green_mask_reader,shot_mask_reader,reward_mask_reader,parts,signature
from paired_glyphs import paired_word_details
from item_words import word_library

def inspect_words(row,kind):
    if kind not in ('item','adena','consumable'):raise ValueError('Unsupported item profile')
    if (not isinstance(row,np.ndarray) or row.dtype!=np.uint8 or row.ndim!=3
            or row.shape[2]!=3 or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048):
        return dict(status='geometry',words=[])
    reader=green_mask_reader(row) if kind=='item' else reward_mask_reader(row,'adena') if kind=='adena' else shot_mask_reader(row)
    masks=[reader(t) for t in ((180,195) if kind=='adena' else (230,250))]
    heights=[]
    for mask in masks:
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return dict(status='edge_pixels',words=[])
        ys=np.flatnonzero(mask.any(1))
        if not len(ys):return dict(status='empty',words=[])
        heights.append((int(ys[0]),int(ys[-1])+1))
    if heights[0]!=heights[1] or heights[0][1]-heights[0][0] not in (9,12):
        return dict(status='height',words=[])
    layouts=[parts(mask,4) for mask in masks]
    if layouts[0]!=layouts[1] or not 1<=len(layouts[0])<=20:
        return dict(status='word_spacing',words=[])
    if any(not 4<=b-c<=9 for (_,c),(b,_) in zip(layouts[0],layouts[0][1:])):
        return dict(status='word_spacing',words=[])
    top,bottom=heights[0]
    known=word_library() if kind=='item' else {}
    results=[]
    for a,b in layouts[0]:
        lo,hi=(mask[top:bottom,a:b] for mask in masks)
        sigs=tuple(signature(mask) for mask in (lo,hi))
        exact=sorted(known.get(sigs,()))
        if b-a<=128:
            value,reason=paired_word_details(lo,hi,kind)
        else:value,reason=None,'geometry'
        results.append(dict(left=a,right=b,whole_word_labels=exact,
                            character_candidate=value,character_reason=reason,
                            signatures=[None if sig is None else [sig[0],format(sig[1],'x')] for sig in sigs]))
    return dict(status='inspected',words=results,
                scope='Offline partial word comparison; no item, grade or quantity authority.')
