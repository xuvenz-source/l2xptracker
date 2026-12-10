"""Same-capture target glyph comparison, with exact height isolation.

Uses existing manually reviewed target records; no additional training,
generated shapes, chat colour pooling or live target authorization.
"""
from functools import lru_cache
from observed_glyph_pairs import build_pair_index
from paired_glyphs import decode_masks_with_index
from target_name_geometry import layout_from_masks
from target_tracking import clean_target

@lru_cache(maxsize=4)
def index(height,temporal):
    if height==8:
        from reviewed_target_glyphs8 import RECORDS,TEMPORAL_RECORDS
    elif height==10:
        from reviewed_target_glyphs import RECORDS,TEMPORAL_RECORDS
    else:raise ValueError('Unsupported target height')
    records=(*RECORDS,*TEMPORAL_RECORDS) if temporal else RECORDS
    return build_pair_index(((label,height,w,lo,hi) for label,w,lo,hi in records),height)

def analyze(masks,reason,*,temporal=False):
    layout,why=layout_from_masks(masks,reason,heights=(8,10))
    if layout is None:return dict(candidate=None,reason=why,height=None,words=[])
    low,high,spans=layout
    height=low.shape[0]
    a,b,pairs=index(height,temporal)
    def lookup(profile,t,h):
        return a if t==160 else b if t==190 else {}
    words=[]
    for x,y in spans:
        value,why=decode_masks_with_index(low[:,x:y],high[:,x:y],'target',3,lookup,
                                         thresholds=(160,190),observed_pairs=pairs)
        words.append(dict(candidate=value,reason=why))
    candidate=clean_target(' '.join(w['candidate'] for w in words)) if all(w['candidate'] is not None for w in words) else None
    reason='candidate' if candidate else next((w['reason'] for w in words if w['candidate'] is None),'grammar')
    return dict(candidate=candidate,reason=reason,height=height,words=words)
