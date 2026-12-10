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

@lru_cache(maxsize=1)
def index():
    base=numeric_index('adena',True,True,True,True)
    extra=build_pair_index(RECORDS,9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(base,extra))

def decode(low,high):
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or low.shape[0]!=9 or not 1<=low.shape[1]<=70):
        return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    text,reason=read(low,high,'adena',4,index())
    if text is None:return None,reason
    if not re.fullmatch(r'[1-9][0-9]{0,6}',text):return None,'numeric_grammar'
    return int(text),'verified'
