"""Reviewed 11:49 Adena digit expansion, exact nine-pixel foregrounds.

Archive SHA256 ef4593f1c2cff8695bf7ef5a10fc02474618d8bfafeb4085e38b63761effdbe3.
Only explicitly annotated rows enter training; the other six fields
remain separate regression controls. No full-number template matching.
"""
import hashlib
import numpy as np
from glyph_core import unpack_mask

TRAINING=(
    (25,282,18,"70e38244109104268110e08c4c66113304d8f8e7c0","70e38244109104260110e088444611330458f8e7c0","11da6538266b026552829a78b9a476f459e172068f7b329c3a755dc6ba252e97"),
    (26,386,19,"f0e1c12640645018dbe18e461268424508c9b3f0e3c0","70e1c12240645018d3e18e461228424508c8b2f0e380","09171cf680ed9c978e00db010f59a5e45516eef58da99babb9c2d99b22c83777"),
    (27,205,18,"70e7c249009140245e1110cc441611070482f8e700","70e7c249009140245e1110c8441611070482f8e700","59dec9d6173e23bc22a6bc3d109a16ed2809869c2a3a813e78e72478e3491894"),
    (30,274,21,"71f830404182041410212102111830fd8100581802f88010","71f810404182041410212102111010fd8100581802f88010","d6430b24c3efb7d5051c98d2390c5f4ceab9744c87448c84b4a18d5264f0e356"),
    (32,171,19,"21f85c01388041100822020440c08810110602f081e0","21f85c01388041100822020440408810110602f081e0","0c4952285650c5ae93db9f46e6030cf054ec60c0a83b9c603846a12df02a3c68"),
    (33,449,20,"0811c18332285214892189121fdf9f08100081020811c0","0811c18322285214892189121fdf9f08100081020811c0","feb790177df5f40e6f36194757b55b4f0832de8ec9a3492c33ffb6b775b0dbc9"),
)
INTERVALS={
    25:((0,5),(7,12),(13,18)),
    26:((0,5),(7,12),(13,19)),
    27:((0,5),(7,12),(13,18)),
    30:((0,5),(7,13),(15,21)),
    32:((0,4),(7,13),(15,19)),
    33:((0,6),(7,13),(14,20)),
}


def masks(record):
    _,_,width,lo,hi,digest=record
    if type(width) is not int or not 1<=width<=70:raise ValueError('Field width')
    raw=tuple(bytes.fromhex(v) for v in (lo,hi))
    if any(len(v)!=(9*width+7)//8 for v in raw):raise ValueError('Field bytes')
    if hashlib.sha256(b''.join(raw)).hexdigest()!=digest:raise ValueError('Field digest')
    if 9*width%8 and any(v[-1]&((1<<(8-9*width%8))-1) for v in raw):
        raise ValueError('Field padding')
    a,b=(unpack_mask(v,9,width) for v in raw)
    if np.any(b&~a):raise ValueError('Non-nested field')
    return a,b


def observations():
    for record in TRAINING:
        source,amount,width,*_=record
        lo,hi=masks(record);intervals=INTERVALS[source]
        digits=str(amount)
        if len(digits)!=len(intervals):raise ValueError('Digit alignment')
        covered=np.zeros(width,bool);previous=0
        for digit,(a,b) in zip(digits,intervals):
            if not previous<=a<b<=width or (a and not 1<=a-previous<=4):
                raise ValueError('Digit spacing')
            if any(not m[:,a].any() or not m[:,b-1].any() for m in (lo,hi)):
                raise ValueError('Digit edges')
            if (a and lo[:,a-1].any()) or (b<width and lo[:,b].any()):
                raise ValueError('Joined ink')
            covered[a:b]=True;previous=b
            yield source,(digit,9,b-a,*(np.packbits(m[:,a:b]).tobytes().hex() for m in (lo,hi)))
        if lo[:,~covered].any() or hi[:,~covered].any():raise ValueError('Unaccounted foreground')
