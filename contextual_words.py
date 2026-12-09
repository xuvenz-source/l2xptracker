"""Exact context-only comparison primitives, never reward authority.

No historical replay fixtures, training overlays or OCR imports.
"""
from glyph_core import distinct_spellings
import paired_glyphs as paired

def contextual_details(low,high,profile):
    """Return candidate, reason. Structural or conflicting reads stay unknown."""
    value,reason=paired.paired_word_details(low,high,profile)
    if value is not None:return value,'strict'
    if reason not in ('no_common_segmentation','ambiguous_segmentation'):
        return None,reason
    context=paired._anchor_context(low,high,profile)
    if context is None:return None,'geometry'
    low,high,_,_,a,b,_=context
    one=distinct_spellings(low,a,ordered_widths=True)
    two=distinct_spellings(high,b,ordered_widths=True)
    if len(one)>1 or len(two)>1:return None,'independent_ambiguous'
    if not one or not two:return None,'independent_missing'
    if one!=two:return None,'independent_conflict'
    # Never use the alternate path for numeric or punctuation-only fields.
    if not any(c.isascii() and c.isalpha() for c in one[0]):
        return None,'not_contextual'
    return one[0],'independent_agreement'

def personal_item_context_details(row,profile='item',*,_layout_for=None):
    """Offline candidate: only the fixed acquisition prefix may use alternate
    segmentation. Every item-name word remains strictly paired. No label
    or previously recognized candidate participates in selecting text.
    """
    from shared_item import _aligned_item_layout,_singular_line
    from item_quantity import claim
    if profile not in ('item','adena'):return None,'profile'
    layout=_aligned_item_layout(row,profile) if _layout_for is None else _layout_for()
    if layout is None:return None,'layout'
    low,high,spans=layout
    if not 4<=len(spans)<=20:return None,'word_count'
    words=[]
    for i,(a,b) in enumerate(spans):
        lo,hi=low[:,a:b],high[:,a:b]
        value,reason=(contextual_details(lo,hi,profile) if i<3 else
                      paired.paired_word_details(lo,hi,profile))
        if value is None:return None,('context_' if i<3 else 'name_')+reason
        words.append(value)
    line=' '.join(words)
    parsed=claim(line)
    if _singular_line(profile,(line,parsed)) is None:return None,'grammar'
    return parsed[1],'candidate'
