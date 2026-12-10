"""Historical character expansion, separate from strict item-identity holdout.

Historical training rows have source provenance but not full item labels.
Do not silently mix them into the identity-held-out corpus.
"""
from collections import Counter
from functools import lru_cache
import re
from historical_glyph_training import observations as historical
from targeted_glyph_training import OBSERVATIONS
from native_item_composition import observations,compile_groups,decode_name
from immutable_glyph_index import frozen_index
from paired_glyphs import THRESHOLDS,profile_index
from glyph_core import unpack_mask


@lru_cache(maxsize=2)
def historical_groups(profile):
    if profile not in ('item','adena'):raise ValueError('Unsupported profile')
    accepted=[];rejected=Counter()
    for source,p,label,h,w,lo,hi in (*historical(profiles=(profile,)),*OBSERVATIONS):
        if p!=profile:continue
        if not re.fullmatch(r"[A-Za-z]{1,2}|[.']",label):
            rejected['not_name_group']+=1;continue
        record=(label,h,w,lo,hi)
        try:compile_groups((record,),h)
        except ValueError:
            rejected['invalid_pair_geometry']+=1;continue
        accepted.append((source,record))
    return tuple(accepted),tuple(sorted(rejected.items()))


@lru_cache(maxsize=32)
def indexes(profile,height,exclude_source=None,*,expanded=True,legacy_veto=True):
    rows=[record for source,_,record in observations(profile) if source!=exclude_source]
    if expanded:
        rows.extend(record for source,record in historical_groups(profile)[0] if source!=exclude_source)
    a,b,pairs=compile_groups(rows,height)
    if not legacy_veto:return a,b,pairs
    t1,t2=THRESHOLDS[profile]
    return (frozen_index(profile_index(profile,t1,height),a,preserve_existing=False),
            frozen_index(profile_index(profile,t2,height),b,preserve_existing=False),pairs)


def inventory(profile,height):
    old=indexes(profile,height,expanded=False,legacy_veto=False)[2]
    new=indexes(profile,height,expanded=True,legacy_veto=False)[2]
    def shapes(idx):
        return {(w,lo,hi) for w,b in idx.items() for lo,hi in b}
    def labels(idx):
        return {v for b in idx.values() for owners in b.values() for v in owners}
    rows,rejections=historical_groups(profile)
    applicable=[(s,r) for s,r in rows if r[1]==height or r[1]==9 and height==12]
    before,after=shapes(old),shapes(new)
    return dict(historical_observations=len(applicable),historical_sources=len({s for s,_ in applicable}),
                baseline_pairs=len(before),expanded_pairs=len(after),new_pairs=len(after-before),
                new_labels=sorted(labels(new)-labels(old)),rejected=dict(rejections),
                scope='Source-labelled historical expansion; full item identities not available.')


def evaluate_words(cases):
    """Exact source-ID exclusion, not identity or session independence."""
    details=[];counts=Counter()
    for source,p,expected,lo,hi in cases:
        if p not in ('item','adena'):continue
        if not re.fullmatch(r"[A-Za-z]+(?:'s)?\.?",expected):continue
        modes={}
        for mode,expanded,veto in (('baseline',False,False),('expanded',True,False),('expanded_veto',True,True)):
            actual,reason=decode_name(lo,hi,p,indexes(p,lo.shape[0],source,expanded=expanded,legacy_veto=veto))
            outcome='abstained' if actual is None else 'correct' if actual==expected else 'wrong'
            modes[mode]=dict(candidate=actual,reason=reason,outcome=outcome)
            counts[mode,outcome]+=1
        details.append(dict(source=source,profile=p,expected=expected,modes=modes))
    return dict(cases=len(details),outcomes={mode:{o:n for (m,o),n in sorted(counts.items()) if m==mode}
                for mode in ('baseline','expanded','expanded_veto')},details=details,
                scope='Historical word replay with exact source-ID exclusion; names and shapes may overlap other captures. No live authority.')
