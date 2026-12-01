"""Exact Small XP geometry from 0.63.20 evidence (17-pixel rows).

Do not infer a missing descender. A bottom-edge pixel is allowed only
with the complete verified 12-row acquired word and the other six
words/digit fields fully inside the common 9-row body.
"""
from functools import lru_cache
import numpy as np
from chat_native import colour_mask, parts, signature
from small_reward import small_xp_library

VERIFIED = {
  "235": {
    "w:You": [
      "9x20:80000440000031128011108511085110851100911030d0",
      "9x20:80000440000031128091108511085110851100911030d0"
    ],
    "w:have": [
      "9x25:8000004000002c3900d102001881248444807e24402112230088d00300",
      "9x25:8000004000002c3900d102001881248444807e24402112230088d00380",
      "9x25:8000004000002c3908d102001881248444807e24402112230088d00300",
      "9x25:8000004000002c3908d102001881248444807e24402112230088d00380"
    ],
    "w:acquired": [
      "12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920c340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000"
    ],
    "d:3": [
      "9x4:e1040110c0"
    ],
    "d:6": [
      "9x6:19002c82184030"
    ],
    "d:0": [
      "9x5:602318c62060"
    ],
    "w:XP": [
      "9x12:01c89051161121071c5108900100",
      "9x12:01c89051171121071c5108900100"
    ],
    "w:and": [
      "9x19:0000200005c5878488109122922462448c48916911a0"
    ],
    "d:1": [
      "9x3:592492e0"
    ],
    "d:5": [
      "9x5:fc21c00420e0"
    ],
    "w:SP.": [
      "9x14:39c20408112044310017005000417104"
    ]
  },
  "245": {
    "w:You": [
      "9x20:80000440000031128011108511085110851100111030d0"
    ],
    "w:have": [
      "9x25:8000004000002c3900d102001881248444807e24402112230088d00300"
    ],
    "w:acquired": [
      "12x46:000000100004000000000017061c8928c1c2001224808109044892204524112248f9189044892204620112248011686346920c340001000000000004000000000010000000"
    ],
    "d:3": [
      "9x4:e1040110c0"
    ],
    "d:6": [
      "9x6:19002c82184030"
    ],
    "d:0": [
      "9x5:602118c62060",
      "9x5:602318c62060"
    ],
    "w:XP": [
      "9x12:01c89051121121051c5108900100"
    ],
    "w:and": [
      "9x19:0000200005c5838488109122922462448c48916911a0"
    ],
    "d:1": [
      "9x3:592492e0"
    ],
    "d:5": [
      "9x5:fc21c00420e0"
    ],
    "w:SP.": [
      "9x14:39c20408112044310007005000417104"
    ]
  }
}

PATTERN=('You','have','acquired',None,'XP','and',None,'SP.')


@lru_cache(maxsize=2)
def verified(threshold):
    return {k:{(s.split(':')[0],int(s.split(':')[1],16)) for s in v}
            for k,v in VERIFIED[str(threshold)].items()}


@lru_cache(maxsize=2)
def digits(threshold):
    # Preserve competing labels rather than replacing an existing digit.
    table={}
    for d in '0123456789':
        for source in (small_xp_library(threshold),verified(threshold)):
            for sig in source.get('d:'+d,()):
                if sig[0].startswith('9x'):
                    table.setdefault(sig,set()).add(d)
    return table


def number(body,table):
    """Full-ink segmentation, including exact internally split digits."""
    if body.ndim!=2 or body.shape[0]!=9 or not 1<=body.shape[1]<=70:
        return None
    ink=body.any(0)
    end=len(ink)
    if not ink[0] or not ink[-1]:
        return None
    ends=np.flatnonzero(ink & ~np.r_[ink[1:],False])+1
    widths={int(shape.split('x')[1]) for shape,_ in table}
    @lru_cache(maxsize=None)
    def paths(start):
        if start==end:return ('',)
        found=set()
        for stop in ends:
            stop=int(stop)
            if stop<=start or stop-start not in widths:continue
            labels=table.get(signature(body[:,start:stop]),())
            if not labels:continue
            nxt=stop
            while nxt<end and not ink[nxt]:nxt+=1
            if stop<end and not 1<=nxt-stop<=4:continue
            for label in labels:
                for tail in paths(nxt):
                    found.add(label+tail)
                    if len(found)>1:return tuple(sorted(found))
        return tuple(sorted(found))
    out=paths(0)
    if len(out)!=1 or not 1<=len(out[0])<=7 or (len(out[0])>1 and out[0][0]=='0'):
        return None
    return int(out[0])


def read_mask(mask,threshold):
    if mask.ndim!=2 or mask.shape[0]!=17 or not 30<=mask.shape[1]<=2048:
        return None
    if mask[0].any() or mask[:,0].any() or mask[:,-1].any():return None
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or int(ys[0]) not in (4,5) or int(ys[-1]-ys[0])+1!=12:return None
    body=mask[ys[0]:ys[-1]+1]
    spans=parts(body,5)
    if len(spans)!=8 or any(not 5<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):return None
    data=verified(threshold)
    values=[]
    for label,(a,b) in zip(PATTERN,spans):
        word=body[:,a:b]
        if label=='acquired':
            if signature(word) not in data['w:acquired']:return None
        else:
            if word[9:].any():return None
            if label is not None:
                if signature(word[:9]) not in data['w:'+label]:return None
            else:
                value=number(word[:9],digits(threshold))
                if value is None:return None
                values.append(value)
    if values[0]<=0:return None
    return tuple(values),int(ys[0]),spans


def recognise(row):
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or row.shape[0]!=17:return None
    reads=[read_mask(colour_mask(row,'xp',t),t) for t in (235,245)]
    return reads[0][0] if reads[0] is not None and reads[0]==reads[1] else None
