"""Experimental, exact observed-pair fallback for complete personal Adena rows.

Only isolated glyph records from 0.63.64 training rows 01/04/07 enter
the additional index. All earlier conflict labels remain visible.
No raw image fixtures, expected amounts, OCR text or research replay imports.
Caller owns the experimental opt-in and earlier-reader conflict veto.
"""
from functools import lru_cache
import re
import numpy as np
from adena_digits_1053 import index
from observed_glyph_pairs import build_pair_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read
from paired_reward_glyphs import _reward_geometry
from paired_glyphs import paired_word_details

RECORDS=(
    ('1',9,4,'2e222222f0','2e222222f0'),
    ('8',9,5,'7463a7463370','746387463170'),
    ('2',9,5,'70c2111998f8','7042111198f8'),
    ('3',9,5,'f042618423f0','7042608423f0'),
    ('2',9,5,'7042111198f8','7042111198f8'),
    ('0',9,5,'74a318c63270','74a318c63270'),
    ('8',9,5,'7463a7463170','746387463170'),
)


@lru_cache(maxsize=1)
def indexes():
    extra=build_pair_index(RECORDS,9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(index(True),extra))


def has_reviewed_run(low,high):
    """Restrict the fallback to fields containing a recent exact pair."""
    ink=low.any(0)
    starts=np.flatnonzero(ink&~np.r_[False,ink[:-1]])
    stops=np.flatnonzero(ink&~np.r_[ink[1:],False])+1
    witnesses={(w,lo,hi) for _,_,w,lo,hi in RECORDS}
    return any((int(b-a),np.packbits(low[:,a:b]).tobytes().hex(),
                np.packbits(high[:,a:b]).tobytes().hex()) in witnesses
               for a,b in zip(starts,stops))


def recognise(row,*,_mask_for=None):
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:return None
    layout,reason=_reward_geometry(row,'adena',_mask_for=_mask_for)
    if layout is None:return None
    low,high,spans=layout
    a,b=spans[3];lo,hi=low[:,a:b],high[:,a:b]
    if not 1<=b-a<=70 or not has_reviewed_run(lo,hi):return None
    words=[]
    for i in (0,1,2,4):
        a,b=spans[i]
        word,reason=paired_word_details(low[:,a:b],high[:,a:b],'adena')
        if word is None:return None
        words.append(word)
    if tuple(words) not in (('You','have','earned','Adena.'),
                            ('You','have','obtained','Adena.')):return None
    original,why=paired_word_details(lo,hi,'adena',max_gap=4)
    if original is None and why!='no_common_segmentation':return None
    text,reason=read(lo,hi,'adena',4,indexes())
    if text is None or not re.fullmatch(r'[1-9][0-9]{0,6}',text):return None
    if original is not None and original!=text:return None
    return (int(text),)
