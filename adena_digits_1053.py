"""10:53 evidence: explicitly staged individual Adena digits, not live authority."""
from functools import lru_cache
import re
import numpy as np
from observed_glyph_pairs import build_pair_index
from observed_numeric_pairs import numeric_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read

# Row 05 visibly reads 228, despite recorded OCR votes 225/226/225.
RECORDS=(('2',9,5,'70c2111998f8','7042111198f8'),
         ('2',9,5,'7042111998f8','7042111198f8'),
         ('8',9,5,'74e3a7463370','7463a7463170'))
# Additional visually verified digit intervals: 11:49 rows 01 (358), 05 (468).
FOLLOWUP=(('3',9,5,'f042618423f0','7042618422f0'),
          ('5',9,5,'fc21e18423f0','fc21e18422e0'),
          ('8',9,5,'74e3a7463370','7463a7463170'),
          ('4',9,6,'1862928bf08208','0862928bf08208'),
          ('6',9,6,'39083e8e187378','39083e8e187278'),
          ('8',9,5,'7463a74e3370','746387463170'))

@lru_cache(maxsize=2)
def index(expanded=True):
    base=numeric_index('adena',True,True,True,True)
    records=(*RECORDS,*FOLLOWUP)
    if expanded:
        from adena_digits_1149 import observations
        records=(*records,*(record for _,record in observations()))
    extra=build_pair_index(records,9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(base,extra))

def decode(low,high,*,expanded=True):
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or low.shape[0]!=9 or not 1<=low.shape[1]<=70):
        return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    text,reason=read(low,high,'adena',4,index(expanded))
    if text is None:return None,reason
    if not re.fullmatch(r'[1-9][0-9]{0,6}',text):return None,'numeric_grammar'
    return int(text),'verified'
