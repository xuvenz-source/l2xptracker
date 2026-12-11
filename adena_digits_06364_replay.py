"""Offline numeric-only experiment using reviewed 0.63.64 yellow fields.

Archive SHA256 68932a38f797a8edc025867eb46c2f10191833c4d1e4ae868bbf34fa44e7850f.
Only the isolated 8s in rows 1,4,7 enter the overlay. No live imports or
complete amount templates. Existing competing labels remain visible.
"""
from functools import lru_cache
import re
import numpy as np
from adena_digits_1149 import masks
from adena_digits_1053 import index,decode
from observed_glyph_pairs import build_pair_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read

FIELDS=(
    (1, 182, 18, "20e3b844321104868120e0884462113084d8f0e7c0", "20e3b844121104860120e088444211308458f0e7c0", "37cb5804188cf5bbc89a77bd6b4f02b51abdcbd9f09c02f94a466000154c944f"),
    (4, 138, 19, "21e1dc024480489031a2031c40244804890193f1e1c0", "20e1dc02448048903182011c40244804890191f1e1c0", "b3f6d8ee7adf004ca43e322a7db5d1d166423307aac1db21c803bec8402ecb01"),
    (7, 208, 18, "70e38249109144245a111388451611470491f8e380", "70e382491091442458111388451611470491f8e380", "84cfe2f349f330b84b1a369c8e24ae183f6936bba05493318e87c3f25cc9c6c6"),
    (10, 184, 19, "20e0dc2218844510d1220e44426fc844110982f8e040", "20e05c2218844510c1220e44422fc844110882f0e040", "6556ee1ec0d063234c0a9023f0e60747518de5565308fc188eb2b5724aabad19"),
    (16, 126, 20, "20e0ee0310201202013e202232062120c2121832f1f1e0", "20e0ee0110201202013e202232042120c2121812f1f1c0", "a73ce29c11a19db96a76ef9ab8954fe586dcb18ae1b2174d28e8d8c1feea38ef"),
    (17, 141, 18, "2030b80ce2050882422110887e2201088042f013c0", "2010b80ce2050882422110887e2201088042f013c0", "9398ab3b2eb00b052c943afb1780ebdbeb6ac7c95f8514d54aa3acff30e472e7"),
    (18, 162, 19, "2073dc100c840090f812118442118842610cd8f0f3e0", "2071dc1004840090f812118442110842610c98f0f3e0", "4160e88c6f9a2310fd0c624f511708bfdd6210804eac32de98c29e11e0c72907"),
    (19, 194, 20, "20e06e19062108a21092210a220fbf2008220102f0e020", "20e02e11062108a21092210a220fbf2000220102f0e020", "0cfb1309c00c62e3be09dff3bb3de9f3818e45dada59368edc24dafc6481f9a7"),
    (20, 146, 20, "2010ee0310205202093e2112321fa12012120132f011e0", "2010ee0310205202093e2112321fa12012120112f011c0", "15f7dfd9e876459af869a967635ecb691ad88f33498801b9d874d7b9a3fda9f7"),
    (21, 153, 19, "21f3dc2004840090f062030640204804090183f1e3c0", "21f3dc2004840090f062030640204804090103f1c3c0", "a34c2fa45379c48593048d037fa1018019d6ca6f8c57768c6082a8ca9a86f1f4"),
    (22, 152, 19, "21f1dc2004840090f012030440218804610118f1c3e0", "21f1dc2004840090f012030440210804610118f1c3e0", "3aa40cdd0bc1d337f115f0ccb22e4ff571ba6fc02d43872e4a6e1ea17806da9e"),
    (23, 168, 19, "2071dc1044840890f9a2119c4214c842890cd3f0f1c0", "2071dc1044840890f982119c42144842890c91f0e1c0", "2c338b60f8187214b4b37ff4fbcfced08ad2ccd5b1ff9748c7f16fed6dc470dc"),
    (24, 172, 20, "21f8ee0081201012010120202202062040c20c18f081f0", "21f8ee0081201012010120202202042040c20c18f081f0", "d48f6a80dd7e29195fd09aa7b6f50ecca528f71ac95f73cbd5b072d948442380"),
    (25, 162, 19, "2071dc1004840090f812118442118842610c98f0e3e0", "2071dc1004840090f812118442110842610498f0e3e0", "baba4d0645cc6bd66a0174785d8ca4dc8e8cf19e68ccaddd87026126859bccff"),
    (26, 219, 20, "7041c09c320842108421104213041f60400c0402f9e1c0", "7041c09c220842108421104212041f60400c0402f9e1c0", "c17e21d49a5b09229aa9400d0cba213ad26d996df1157489229bb8b6f9210841"),
    (27, 200, 18, "70e38249209144245111144c451611470492f8e380", "70e382492091442451111448451611470492f8e380", "561cba3b5b29fe51cf9a0f61acad73121c0208ad1b1ccb7291ace38b2a65917a"),
)
TRAINING={1:(7,12),4:(14,19),7:(13,18)}

def observations():
    for field in FIELDS:
        source=field[0]
        if source not in TRAINING:continue
        low,high=masks(field);a,b=TRAINING[source]
        for mask in (low,high):
            if not mask[:,a].any() or not mask[:,b-1].any():
                raise ValueError('Missing reviewed edges')
            if (a and mask[:,a-1].any()) or (b<mask.shape[1] and mask[:,b].any()):
                raise ValueError('Joined digit')
        yield source,('8',9,b-a,*(np.packbits(m[:,a:b]).tobytes().hex() for m in (low,high)))

@lru_cache(maxsize=1)
def overlay():
    extra=build_pair_index(tuple(r for _,r in observations()),9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(index(True),extra))

# Same three training fields, reviewed individual digit boundaries.
# The thirteen reserved fields remain excluded from all training.
ALL_INTERVALS={1:((0,4),(7,12),(13,18)),
               4:((0,4),(7,12),(14,19)),
               7:((0,5),(7,12),(13,18))}


def all_digit_observations():
    for field in FIELDS:
        source,amount,width,*_=field
        if source not in ALL_INTERVALS:continue
        low,high=masks(field)
        intervals=ALL_INTERVALS[source]
        digits=str(amount)
        if len(digits)!=len(intervals):raise ValueError('Digit count')
        covered=np.zeros(width,bool)
        previous=0
        for digit,(a,b) in zip(digits,intervals):
            if not previous<=a<b<=width or (a and not 1<=a-previous<=4):
                raise ValueError('Digit spacing')
            for mask in (low,high):
                if not mask[:,a].any() or not mask[:,b-1].any():
                    raise ValueError('Missing reviewed edges')
                if (a and mask[:,a-1].any()) or (b<width and mask[:,b].any()):
                    raise ValueError('Joined digit')
            covered[a:b]=True;previous=b
            yield source,(digit,9,b-a,*(np.packbits(m[:,a:b]).tobytes().hex() for m in (low,high)))
        if low[:,~covered].any() or high[:,~covered].any():
            raise ValueError('Unaccounted field pixels')


@lru_cache(maxsize=1)
def full_training_overlay():
    extra=build_pair_index(tuple(r for _,r in all_digit_observations()),9)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(index(True),extra))


def candidate(low,high,*,all_digits=False):
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2
            or low.shape!=high.shape or low.shape[0]!=9 or not 1<=low.shape[1]<=70):
        return None,'geometry'
    if np.any(high & ~low):return None,'non_nested'
    text,reason=read(low,high,'adena',4,full_training_overlay() if all_digits else overlay())
    if text is None:return None,reason
    if not re.fullmatch(r'[1-9][0-9]{0,6}',text):return None,'numeric_grammar'
    return int(text),'verified'

def evaluate():
    return [(r[0],r[1],decode(*masks(r)),candidate(*masks(r))) for r in FIELDS]
