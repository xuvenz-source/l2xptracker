"""Developer-only numeric diagnostics; no reward candidates or pixel repair."""
from glyph_core import distinct_spellings
from paired_glyphs import THRESHOLDS,profile_index
from paired_reward_glyphs import _reward_bodies,word_layouts,_numeric_position
import re

def numeric_threshold_audit(row,kind,expected,*,_mask_for=None):
    """Compare exact per-mask numeric spellings after unique layout gates.

    Even when the two layouts disagree, use their original independent
    bounds, not a union, intersection, inferred pixel or digit substitution.
    A matching spelling is a research observation, not a paired candidate.
    Reference amounts only score the result, never choose a path.
    """
    bodies,reason=_reward_bodies(row,kind,_mask_for=_mask_for)
    if bodies is None:return dict(status=reason,positions=[])
    layouts=[word_layouts(mask,kind) for mask in bodies]
    if not all(layouts):return dict(status='word_layout',positions=[])
    if any(len(v)!=1 for v in layouts):return dict(status='ambiguous_word_layout',positions=[])
    lo,hi=(v[0] for v in layouts)
    positions=[]
    for i,target in zip((j for j in range(len(lo)) if _numeric_position(kind,j)),expected):
        a,b=lo[i];c,d=hi[i]
        # Require intersecting corresponding spans. A word at a different
        # position must not be treated as a competing numeric spelling.
        if max(a,c)>=min(b,d):
            positions.append(dict(position=i,status='disjoint_bounds'))
            continue
        paths=[distinct_spellings(mask[:,x:y],profile_index(kind,t,mask.shape[0]),
                    ordered_widths=True,max_gap=4)
               for mask,t,(x,y) in zip(bodies,THRESHOLDS[kind],(lo[i],hi[i]))]
        def classify(p):
            if not p:return 'missing'
            if len(p)>1:return 'ambiguous'
            if not re.fullmatch(r'0|[1-9][0-9]{0,6}',p[0]):return 'non_numeric'
            return 'correct' if p[0]==str(target) else 'wrong'
        states=[classify(p) for p in paths]
        comparable=all(s in ('correct','wrong') for s in states)
        relation=('agree' if paths[0]==paths[1] else 'conflict') if comparable else 'not_comparable'
        positions.append(dict(position=i,status='compared',bounds='same' if (a,b)==(c,d) else 'different',
                              low=states[0],high=states[1],relation=relation))
    return dict(status='layout_verified' if lo==hi else 'word_bounds',positions=positions)
