"""Opt-in comparison of staged 0.63.59 numeric and blue grade fields.

No live reward authority. XP keeps the existing followup index. The SP
and Adena additions are local to their own field. Grade is compared only
on a three-word, nine-pixel blue row with agreed geometry and clear edges.
"""
import re
from observed_numeric_pairs import decode_field
from observed_glyph_pairs import row_layout


def decode_numeric(low,high,field):
    if field=='adena':
        from adena_digits_1053 import decode
        return decode(low,high)
    if field=='sp':
        from sp_grade_1149 import decode
        return decode(low,high,'sp',expanded=True)
    return decode_field(low,high,field,followup=True)


def grade_reference(text):
    """Only score the exact reviewed hyphenated grade grammar."""
    if not isinstance(text,str):return None
    match=re.fullmatch(r'Use (?:Soulshot|Spiritshot|Blessed Spiritshot): ([DCBAS]-Grade\.)',text)
    return match[1] if match else None


def inspect_grade(row):
    modes=('followup_06357','staged_06359')
    def reject(reason):return {mode:dict(value=None,reason=reason) for mode in modes}
    layout,reason=row_layout(row,'consumable')
    if layout is None:return reject(reason)
    low,high,spans,bottom_edge=layout
    if bottom_edge:return reject('edge_pixels')
    # Four words may represent Blessed Spiritshot; use the final word
    # only and do not infer surrounding text or authorize a use event.
    if low.shape[0]!=9 or len(spans) not in (3,4):return reject('grade_layout')
    from sp_grade_1149 import decode
    a,b=spans[-1];result={}
    for mode,expanded in zip(modes,(False,True)):
        value,why=decode(low[:,a:b],high[:,a:b],'grade',expanded=expanded)
        result[mode]=dict(value=value,reason=why)
    return result
