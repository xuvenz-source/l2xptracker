"""Staged 11:49 SP and blue grade field comparisons; no live acceptance."""
from functools import lru_cache
import re
from observed_glyph_pairs import build_pair_index,observed_index
from observed_numeric_pairs import numeric_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read
from paired_glyphs import nested_word_masks

# Training only: row 02/04 SP, row 09 grade. Row 10/13 and SP 14/15/16
# are source-separated controls; SP 14 repeats the row 02 field exactly.
SP_RECORDS=(
    ('8',9,5,'746287463060','746203463060'),
    ('2',9,5,'7042110000f8','7042110000f8'),
    ('8',9,5,'746287463170','746283463060'),
)
GRADE_RECORDS=(
    ('D',9,7,'f10a0418306042f0','f10a0418306042f0'),
    ('-',9,3,'0001c000','0001c000'),
    ('G',9,7,'1c820408f060a13c','1c800408f060a13c'),
    ('r',9,3,'02c92480','02c92480'),
    ('a',9,5,'001c10a63168','001c10a63168'),
    ('d',9,5,'085e18c63168','084e18c63168'),
    ('e',9,5,'000c18fe0038','000c187e0030'),
    ('.',9,1,'0180','0180'),
)


@lru_cache(maxsize=4)
def indexes(field,expanded=False):
    if field=='sp':
        base=numeric_index('sp',True,True,True,True)
        records=SP_RECORDS
    elif field=='grade':
        base=observed_index('consumable',9,True)
        records=GRADE_RECORDS
    else:raise ValueError('Unsupported field')
    if not expanded:return base
    extra=build_pair_index(records,9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(base,extra))


def decode(low,high,field,*,expanded=False):
    if field not in ('sp','grade'):return None,'unsupported_field'
    masks,reason=nested_word_masks(low,high)
    if masks is None:return None,reason
    low,high=masks
    if low.shape[0]!=9 or low.shape[1]>70:return None,'geometry'
    text,reason=read(low,high,'xp' if field=='sp' else 'consumable',
                    4 if field=='sp' else 3,indexes(field,expanded))
    if text is None:return None,reason
    if field=='sp':
        if not re.fullmatch(r'(?:0|[1-9][0-9]{0,6})',text):return None,'numeric_grammar'
        return int(text),'verified'
    # A grade field is not an entire consumable message. Do not
    # convert an O or zero to D based on expected game grammar.
    if not re.fullmatch(r'[DCBAS]-Grade\.',text):return None,'grade_grammar'
    return text,'verified'
