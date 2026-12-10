"""Offline 8px target profile with observed weak-edge pairs and narrow gaps.

551/553 training, 560 separate expansion, six later-evaluated visible
frames retained as controls for those modes. The full reviewed cohort
adds their exact variants for future prospective testing, not holdout
credit. Joined ew remains intact. No live authority.
"""
from functools import lru_cache
import numpy as np
from glyph_core import ink_bounds,column_spans
from observed_glyph_pairs import build_pair_index
from paired_glyphs import decode_observed_masks
from reviewed_target_glyphs8 import RECORDS,TEMPORAL_RECORDS
from target_tracking import clean_target

NEW=(
('K',5,'8ca98e5a51','8ca98a4a51'),
('a',5,'001c17c62f','001c13c62d'),
('d',5,'085f18c62f','085f18c62d'),
('i',1,'bf','bf'),
('f',4,'34e44444','34644444'),
('W',10,'8c5324c9025284c33084','80030449024004833084'),
('e',5,'001d1fc20f','001d1fc20e'),
('r',3,'03c924','02c924'),
('ew',13,'0000001d13119fa8411a0ccf26','0000001d03118fa8410a04ce20'),
('o',5,'001d18c62e','001d08c60e'),
('l',1,'ff','ff'),
('K',5,'8ca98a5a51','8ca98a4251'),
('a',5,'001c17c62d','001c13c62d'),
('W',10,'8c5324c9025284833084','80030449020004833084'),
('ew',13,'0000001d13119fa8411a0ccf26','0000001c03118fa0410a04ce20'),
)
EXPANSION=(
('f',4,'34f44444','34e44444'),
('W',10,'8c5324c9025284833084','880304c9024004823084'),
('ew',13,'0000001d13159fac411a0ccf26','0000001d03118fa8410a04ce20'),
('f',4,'34e44444','34e44444'),
)

REVIEWED_CONTROLS=(
('K', 5, '8ca98e5a71', '8ca98e5a51'),
('a', 5, '003c17c63f', '001c17c62d'),
('d', 5, '085f18c62f', '085f18c62f'),
('f', 4, '74e44444', '34e44444'),
('W', 10, '8c5324c9025284833084', '80030449024004833084'),
('ew', 13, '0000001d13159fac411a0ccf26', '0000001d13118fa8410a04ce20'),
('W', 10, '8c4324c9025284833084', '80030449020004833084'),
('ew', 13, '0000001d13119fa8411a0ccf26', '0000001d03118fa0410a04ce20'),
('W', 10, '8c5324c9025284833084', '88030449024004833084'),
('ew', 13, '0000001d13119fac411a0ccf26', '0000001d03118fa8410a04ce20'),
('W', 10, '8c5324c9025284833084', '88030449020004833084'),
('ew', 13, '0000001d13159fa8411a0ccf26', '0000001d13118fa8410a0cce20'),
('W', 10, '8c4324c9025284833084', '80030449024004833084'),
('K', 5, '8ca98e5a51', '8ca98a4251'),
)

# 04:21 bundle frame 2246 only. Frames 2247/2251 share this exact
# foreground pair; 2254 and 2262 remain reserved novel-variant controls.
FOLLOWUP=(('G',6,'3918209e144f','3908209e144e'),)

@lru_cache(maxsize=4)
def index(expanded=False,reviewed=False,followup=False):
    records=(*RECORDS,*TEMPORAL_RECORDS,*NEW,*(EXPANSION if expanded or reviewed or followup else ()),
             *(REVIEWED_CONTROLS if reviewed or followup else ()),
             *(FOLLOWUP if followup else ()))
    return build_pair_index(((label,8,w,lo,hi) for label,w,lo,hi in records),8,allow_weak_high_edges=True)

def name_layout(masks,reason):
    """Geometry-only 8px layout shared by decoding and evidence auditing."""
    if masks is None:return None,reason
    if not isinstance(masks,(tuple,list)) or len(masks)!=2:return None,'geometry'
    low,high=masks
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or not 7<=low.shape[0]<=32 or not 12<=low.shape[1]<=512):return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    if any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in masks):
        return None,'edge_pixels'
    bounds=ink_bounds(low)
    if bounds is None or bounds!=ink_bounds(high):return None,'threshold_bounds'
    y,z,x,w=bounds
    if z-y!=8:return None,'unreviewed_height'
    low,high=low[y:z,x:w],high[y:z,x:w]
    # Fixed narrow-gap hypothesis: internal gaps <=2, word gaps >=3.
    # The existing target profile remains unchanged; do not use labels to
    # choose a gap. The upper mask may lose edges, but cannot add ink.
    spans=column_spans(np.flatnonzero(low.any(0)),3)
    if not 1<=len(spans)<=16 or any(b-a>128 for a,b in spans):return None,'word_geometry'
    if any(not 3<=b-c<=8 for (_,c),(b,_) in zip(spans,spans[1:])):return None,'word_spacing'
    return (low,high,spans),'layout_verified'


def analyze(masks,reason,*,expanded=False,reviewed=False,followup=False):
    def result(candidate,why,words=()):
        return dict(candidate=candidate,reason=why,words=list(words))
    layout,why=name_layout(masks,reason)
    if layout is None:return result(None,why)
    low,high,spans=layout
    a,b,pairs=index(expanded or reviewed or followup,reviewed or followup,followup)
    def lookup(profile,t,h):return a if t==160 else b if t==190 else {}
    words=[]
    for left,right in spans:
        value,why=decode_observed_masks(low[:,left:right],high[:,left:right],'target',2,lookup,pairs,
                                       thresholds=(160,190),weak_edges=True)
        words.append(dict(candidate=value,reason=why))
    failed=next((w for w in words if w['candidate'] is None),None)
    if failed is not None:return result(None,failed['reason'],words)
    candidate=clean_target(' '.join(w['candidate'] for w in words))
    return result(candidate,'candidate' if candidate else 'grammar',words)
