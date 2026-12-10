"""Separately staged green/yellow observed-pair expansion; offline only."""
from functools import lru_cache
from types import MappingProxyType
from glyph_data_06358 import RECORDS
from observed_glyph_pairs import build_pair_index,observed_index,row_layout
from paired_glyphs import THRESHOLDS,profile_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read
from shared_item import _item_layout_details


@lru_cache(maxsize=4)
def index(profile,height,expanded=False):
    if profile not in RECORDS or height not in (9,12):
        raise ValueError('Unsupported staged chat profile')
    t1,t2=THRESHOLDS[profile]
    if profile=='adena':
        a,b,pairs=observed_index(profile,height,True)
    else:
        a,b=profile_index(profile,t1,height),profile_index(profile,t2,height)
        pairs=MappingProxyType({})
    if not expanded:return a,b,pairs
    extra=build_pair_index(((label,h,y-x,lo,hi) for _,label,x,y,h,lo,hi in RECORDS[profile]),
                           height,allow_baseline_padding=True)
    # Preserve conflicts rather than overwriting an old label. Both
    # independent and witnessed indexes must agree for the full path.
    return (frozen_index(a,extra[0],preserve_existing=False),
            frozen_index(b,extra[1],preserve_existing=False),
            frozen_index(pairs,extra[2],preserve_existing=False))


def inspect(row,profile,*,expanded=False):
    if profile=='adena':
        geometry,reason=row_layout(row,profile)
        if geometry is not None:geometry=geometry[:3]
    elif profile=='item':
        geometry,reason=_item_layout_details(row,profile)
    else:return dict(candidate=None,reason='unsupported_profile',words=[])
    if geometry is None:return dict(candidate=None,reason=reason,words=[])
    lo,hi,spans=geometry
    indexes=index(profile,lo.shape[0],expanded)
    words=[]
    for start,stop in spans:
        value,why=read(lo[:,start:stop],hi[:,start:stop],profile,3,indexes)
        words.append(dict(candidate=value,reason=why))
    candidate=' '.join(w['candidate'] for w in words) if all(w['candidate'] is not None for w in words) else None
    return dict(candidate=candidate,reason='candidate' if candidate is not None else
                next(w['reason'] for w in words if w['candidate'] is None),words=words)
