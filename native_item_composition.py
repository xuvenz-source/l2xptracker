"""Offline native personal item composition, with identity-held-out corpora.

No item dictionary, complete word templates, expected name, OCR votes or
live tracking authority enter the name decoder. Legacy indexes can only
veto an already witnessed composition, never supply a missing group.
"""
from functools import lru_cache
import re
import numpy as np
from glyph_data_06358 import RECORDS as EARLIER
from item_glyph_data_1053 import RECORDS as LATEST
from item_glyph_data_1149 import RECORDS as NEW,NAME as NEW_NAME
from item_glyph_data_1149_variety import RECORDS as VARIETY
from item_glyph_data_06354 import RECORDS as REVIEWED_06354
from observed_glyph_pairs import build_pair_index
from paired_glyphs import THRESHOLDS,profile_index,nested_word_masks
from immutable_glyph_index import frozen_index
from observed_word_cache import read
from contextual_words import contextual_details
from shared_item import _item_layout_details,_singular_line
from item_quantity import claim

NAMES={'item':'Varnish','adena':'Bloody Axe Insignia'}


def observations(profile):
    if profile not in NAMES:raise ValueError('Unsupported item profile')
    for word,label,x,y,h,lo,hi in EARLIER[profile]:
        if word>=3:
            yield '0728',NAMES[profile],(label,h,y-x,lo,hi)
    for source,p,name,word,label,x,y,h,lo,hi in LATEST:
        if p==profile:
            yield '1053/row-%02d'%source,name,(label,h,y-x,lo,hi)
    if profile=='item':
        for source,word,label,x,y,h,lo,hi in NEW:
            yield '1149/row-%02d'%source,NEW_NAME,(label,h,y-x,lo,hi)
    for source,p,name,word,label,x,y,h,lo,hi in VARIETY:
        if p==profile:
            yield '1149/row-%02d'%source,name,(label,h,y-x,lo,hi)
    if profile=='item':
        for source,name,word,label,x,y,h,lo,hi in REVIEWED_06354:
            yield '06354/'+source,name,(label,h,y-x,lo,hi)


def compile_groups(records,height):
    records=tuple(records)
    # A group is an explicitly reviewed single glyph or joined pair,
    # never a whole word longer than two chars or a message template.
    if any(not re.fullmatch(r"[A-Za-z]{1,2}|[.']",label) for label,*_ in records):
        raise ValueError('Unsupported name glyph group')
    return build_pair_index(records,height,allow_baseline_padding=height==12)


@lru_cache(maxsize=24)
def name_indexes(profile,height,exclude_name=None,legacy_veto=True):
    if profile not in NAMES or height not in (9,12):
        raise ValueError('Unsupported item composition profile')
    corpus=[r for _,name,r in observations(profile)
            if exclude_name is None or name.casefold()!=exclude_name.casefold()]
    a,b,pairs=compile_groups(corpus,height)
    if not legacy_veto:return a,b,pairs
    t1,t2=THRESHOLDS[profile]
    return (frozen_index(profile_index(profile,t1,height),a,preserve_existing=False),
            frozen_index(profile_index(profile,t2,height),b,preserve_existing=False),pairs)


def decode_name(low,high,profile,indexes):
    if profile not in NAMES:return None,'unsupported_profile'
    masks,reason=nested_word_masks(low,high)
    if masks is None:return None,reason
    return read(*masks,profile,3,indexes)


def inspect(row,profile,indexes,*,_layout_for=None):
    """Read a complete personal singular acquisition, or abstain.

    Report name words even when prefix fails to distinguish coverage from
    context defects. Context keeps the existing native fixed-prefix
    comparison; no numeric, stacked, party or currency acceptance here.
    """
    if profile not in NAMES:return dict(candidate=None,reason='unsupported_profile',words=[])
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:
        return dict(candidate=None,reason='geometry',words=[])
    if _layout_for is None:
        layout,reason=_item_layout_details(row,profile)
    else:
        layout=_layout_for();reason='layout'
    if layout is None:return dict(candidate=None,reason=reason,words=[])
    low,high,spans=layout
    if not 4<=len(spans)<=20:return dict(candidate=None,reason='word_count',words=[])
    # Keep the compiled index height tied to geometry via caller's
    # explicit height-specific provider, not recognition outcomes.
    idx=indexes(low.shape[0])
    words=[]
    for i,(a,b) in enumerate(spans):
        value,why=(contextual_details(low[:,a:b],high[:,a:b],profile) if i<3 else
                   decode_name(low[:,a:b],high[:,a:b],profile,idx))
        words.append(dict(role='context' if i<3 else 'name',candidate=value,reason=why))
    for i,w in enumerate(words):
        if w['candidate'] is None:return dict(candidate=None,reason=w['role']+'_'+w['reason'],words=words)
        if i<3 and w['candidate'] not in (('You',),('have',),('obtained','earned'))[i]:
            return dict(candidate=None,reason='context_grammar',words=words)
        if i>=3 and not re.fullmatch(r"[A-Za-z]+(?:'s)?"+(r"\." if i==len(words)-1 else ''),w['candidate']):
            return dict(candidate=None,reason='name_grammar',words=words)
    line=' '.join(w['candidate'] for w in words)
    parsed=claim(line)
    candidate=parsed[1] if _singular_line(profile,(line,parsed)) is not None else None
    return dict(candidate=candidate,reason='candidate' if candidate else 'grammar',words=words)


def evaluate(cases):
    """Leave all records of a name out, including earlier snapshots.

    The isolated-name mode excludes legacy name indexes completely.
    The stricter mode consults them only for veto. Expected names are
    used to form the split and score, never to select recognition paths.
    """
    details=[]
    for source,profile,name,row in cases:
        modes={}
        for mode,veto in (('character_only',False),('legacy_veto',True)):
            result=inspect(row,profile,lambda h:name_indexes(profile,h,name,veto))
            candidate=result['candidate']
            actual_words=[w['candidate'] for w in result['words'] if w['role']=='name']
            expected_words=(name+'.').split()
            word_outcomes=['abstained' if a is None else 'correct' if a==b else 'wrong'
                for a,b in zip(actual_words,expected_words)] if len(actual_words)==len(expected_words) else []
            modes[mode]=dict(result,outcome='abstained' if candidate is None else
                  'correct' if candidate==('You',name,1) else 'wrong',word_outcomes=word_outcomes)
        details.append(dict(source=source,profile=profile,name=name,modes=modes))
    return details
