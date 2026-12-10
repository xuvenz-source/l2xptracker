"""Offline explicit green stack composition; quantities never inferred from names."""
from functools import lru_cache
import re
import numpy as np
from targeted_glyph_training import OBSERVATIONS
from observed_glyph_pairs import build_pair_index
from immutable_glyph_index import frozen_index
from paired_glyphs import THRESHOLDS,profile_index,nested_word_masks
from observed_word_cache import read
from native_item_composition import decode_name
from contextual_words import contextual_details
from shared_item import _item_layout_details,_leading_stack
from item_quantity import claim


@lru_cache(maxsize=4)
def quantity_indexes(height,legacy_veto=True):
    if height not in (9,12):raise ValueError('Unsupported stack glyph height')
    records=[(label,h,w,lo,hi) for _,p,label,h,w,lo,hi in OBSERVATIONS
             if p=='item' and re.fullmatch('[0-9]',label)]
    a,b,pairs=build_pair_index(records,height,allow_baseline_padding=height==12)
    if not legacy_veto:return a,b,pairs
    t1,t2=THRESHOLDS['item']
    return (frozen_index(profile_index('item',t1,height),a,preserve_existing=False),
            frozen_index(profile_index('item',t2,height),b,preserve_existing=False),pairs)


def quantity_details(low,high,*,legacy_veto=True):
    masks,reason=nested_word_masks(low,high)
    if masks is None:return None,reason
    if masks[0].shape[1]>70:return None,'geometry'
    text,reason=read(*masks,'item',3,quantity_indexes(masks[0].shape[0],legacy_veto))
    if text is None:return None,reason
    if not re.fullmatch('[1-9][0-9]{0,8}',text):return None,'quantity_grammar'
    return int(text),'verified'


def inspect_stack(row,indexes,*,legacy_veto=True,_layout_for=None,
                  _quantity_reader=None,_name_reader=None):
    """Explicit green leading-stack comparison, not a fallback to singular.

    The quantity uses its own observed digit corpus and the independent
    threshold veto. No Adena/XP/target glyph transfer. No OCR or expected
    item name enters any decoder. A failed amount or name never produces
    a candidate, and a leading quantity of 1 remains outside this pilot.
    """
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:
        return dict(candidate=None,reason='geometry',quantity=None)
    if _layout_for is None:
        layout,reason=_item_layout_details(row,'item')
    else:
        layout=_layout_for();reason='layout'
    if layout is None:return dict(candidate=None,reason=reason,quantity=None)
    low,high,spans=layout
    if not 5<=len(spans)<=20:return dict(candidate=None,reason='word_count',quantity=None)
    def reject(reason,quantity=None):return dict(candidate=None,reason=reason,quantity=quantity)
    prefix=[]
    for i,(a,b) in enumerate(spans[:3]):
        text,why=contextual_details(low[:,a:b],high[:,a:b],'item')
        if text is None:return reject('context_'+why)
        if text not in (('You',),('have',),('obtained','earned'))[i]:return reject('context_grammar')
        prefix.append(text)
    a,b=spans[3]
    amount,why=(quantity_details(low[:,a:b],high[:,a:b],legacy_veto=legacy_veto)
                if _quantity_reader is None else _quantity_reader(low[:,a:b],high[:,a:b]))
    if amount is None:return reject('quantity_'+why)
    if not 2<=amount<=999999999:return reject('quantity_grammar')
    names=[];idx=indexes(low.shape[0]) if _name_reader is None else None
    for i,(a,b) in enumerate(spans[4:],4):
        text,why=(decode_name(low[:,a:b],high[:,a:b],'item',idx)
                  if _name_reader is None else _name_reader(low[:,a:b],high[:,a:b],'item'))
        if text is None:return reject('name_'+why,amount)
        if not re.fullmatch('[A-Za-z]+'+(r'\.' if i==len(spans)-1 else ''),text):
            return reject('name_grammar',amount)
        names.append(text)
    line=' '.join([*prefix,str(amount),*names])
    parsed=claim(line)
    if _leading_stack('item',(line,parsed))!=line:return reject('claim',amount)
    return dict(candidate=parsed[1],reason='candidate',quantity=amount)
