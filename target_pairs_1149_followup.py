"""Additional 11:49 8px target variants; exact source-bound XOR deltas.

The 968/969/970 name foregrounds are identical. Only 968 contributes
observations. 966 and 968 are the only additional training frames.
971 and 972 remain control fixtures. No target state or live authority.
"""
import hashlib
from functools import lru_cache
import numpy as np
from glyph_core import unpack_mask
from target_pairs_1149 import FIXTURES,ANNOTATIONS,masks,index as previous_index
from target_pairs_06357 import name_layout
from observed_glyph_pairs import build_pair_index
from immutable_glyph_index import frozen_index

TRAINING=(966,968)
DELTAS={
    966:('f782ec5e5b7bd4d08f7815caebd9e9fd9ed2a4aa03ab665095d9c82c925af345',((28,2),(36,128),(100,8),(103,2),(146,8))),
    968:('2a647b773197d86c00f9f64ced05a0ab6de663542ecdb5226e6cefbe2058b92b',((9,32),(52,2),(71,1),(81,32),(99,64),(100,8),(141,1))),
    971:('2bc11a14955c657e498c1f85f5c7bece8e6e57bea8965167a04b548b16861d7d',((9,32),(33,32),(36,128),(52,2),(58,32),(71,1),(81,17),(91,16),(146,8))),
    972:('5ee557565489ebc1236a612b0e03858bc933584ba5f21407d645f5f1a340a054',((9,32),(46,160),(52,64),(81,32),(99,64),(100,8),(103,2),(105,16),(141,1))),
}


def variant(source):
    reference=next(r for r in FIXTURES if r[0]==964)
    pair=masks(reference)
    raw=bytearray(b''.join(np.packbits(m[1:-1,1:-1]).tobytes() for m in pair))
    digest,delta=DELTAS[source]
    if len(raw)!=154:raise ValueError('Reference dimensions')
    seen=set()
    for i,v in delta:
        if type(i) is not int or not 0<=i<len(raw) or i in seen or not 1<=v<=255:
            raise ValueError('Invalid foreground delta')
        seen.add(i);raw[i]^=v
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Variant digest')
    return tuple(np.pad(unpack_mask(bytes(raw[i*77:(i+1)*77]),8,77),1) for i in (0,1))


def observations():
    for source in TRAINING:
        geometry,why=name_layout(variant(source),'geometry_verified')
        if geometry is None:raise ValueError(why)
        low,high,spans=geometry
        annotations=ANNOTATIONS[964]
        if len(spans)!=len(annotations):raise ValueError('Word count')
        for (a,b),groups in zip(spans,annotations):
            lo,hi=low[:,a:b],high[:,a:b];covered=np.zeros(b-a,bool)
            for label,x,y in groups:
                if not 0<=x<y<=b-a or covered[x:y].any():
                    raise ValueError('Invalid interval')
                if (x and lo[:,x-1].any()) or (y<b-a and lo[:,y].any()):
                    raise ValueError('Cut ink')
                covered[x:y]=True
                yield source,(label,8,y-x,*(np.packbits(m[:,x:y]).tobytes().hex() for m in (lo,hi)))
            if lo[:,~covered].any() or hi[:,~covered].any():raise ValueError('Unaccounted ink')


@lru_cache(maxsize=1)
def index():
    base=previous_index(True)
    extra=build_pair_index((r for _,r in observations()),8,allow_weak_high_edges=True)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(base,extra))
