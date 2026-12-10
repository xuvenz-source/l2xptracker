"""Exact Small XP geometry from 0.63.20 evidence (17-pixel rows).

Do not infer a missing descender. A bottom-edge pixel is allowed only
with the complete verified 12-row acquired word and the other six
words/digit fields fully inside the common 9-row body.
"""
import base64
import json
import zlib
from functools import lru_cache
import numpy as np
from chat_native import colour_mask, parts, signature
from small_reward import small_xp_library
from glyph_core import segment_spellings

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

# Exact threshold-specific word and individual digit masks extracted from
# 83 visually annotated historical XP observations, 0.63.3–0.63.17.
# No whole reward amounts, player names or background data.
_HISTORICAL = 'eNrdVctu2zAQ/BedjWJ3+VryKwL0kqDwwaVktJcWLZA2QOB/74ik3LiVZSFxgqI8UNBqdnZIroaPnRjXpceuT9ylD118MMlFsVEG6jZ4tUkGKSNQt90AJxXnUiArzISx14KdQlxDBW0q2qaByRI+5YkXAd8CBWkr0idSL1H0455UqNG4qeg+C2dCGWoCn4RGzQUdJqp9ZpDwCEf1+lGP+q0XxWSgY9J/DE2rjROVIVHPansiafhj0J0G5QQJmp/p/c27SsQ2mZgFapQZD2uwWxyIHDbNcoDWQgNcuIQrzLc3jVgScdZIjvGVsejA2WH5EXlUtQGjS5hCePf1vjIKJR1P19pxJoMEpYgTU3cylZihvtY4zdIVWaXqLn+7//x96MfSLA8WbVBG6a8qoL4H8gZLEM0G20MsYhV7RBEVEcZWObFcwvvI+jvshWoYD6/eWB+FsrFTkTae1mpPrOsNJQ1vIUleQVI9xy9968dYtMk4uew0qNVRAMhRCHVQMaMoezTCrmV/2v0YWvO52katkmQTSXse+Rg8EGhBQGEAD8ko2aDbFP+c0daIaxjiyxjyizXkBQ3bw6bDQZ2z5wU3Pmu9z3XaeVulc7ZK5i9bpRmnnVCLTrvCP2nWP82z/VOKN7o5//wDExYxfgWPX8ETZnhWeDXPuC6f9+qFrHgx67oOz9W7+B9y+CtKurLD8/95D+YrXDrmwqWzeZ2LitZdVHT+kqDVV932cPgFjM6Muw=='
# Exact word and individual digit observations from native 0.63.21 rows
# 07,08,10,12,13,16. No whole-reward templates or inferred pixels.
XP_06321 = {
  "235": {
    "w:You": [
      "9x20:80000440000031128091108511085110851100911030d0",
      "9x20:80000440000831128091108511085110851100911030d0"
    ],
    "w:have": [
      "9x25:8000004000002c3908d102001881248444807e24402112230088d00380",
      "9x25:8000004000002c3908d102001881248444907e24402112230088d00380",
      "9x25:8000004000002c3908d102401881248c44907e24402112230088d00380",
      "9x25:8000004000002c3908d102401881248c44907e24442112230088d00380"
    ],
    "w:acquired": [
      "12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c3c2001224808109044892224524112248f9189044892204620112248011686346920e340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c3c2011224808109044892224524112248f9189044892204624112248011686346920e340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c3c2011224809109044892224524112248f9189044892204620112248011686346920e340001000000000004000000000010000000"
    ],
    "d:1": [
      "9x3:592492e0",
      "9x4:2e22222270"
    ],
    "d:3": [
      "9x4:e1040110c0",
      "9x4:e1060110c0",
      "9x4:e1060112c0"
    ],
    "d:8": [
      "9x5:746287463060",
      "9x5:746287463070",
      "9x5:746287463170"
    ],
    "w:XP": [
      "9x12:01c89051171121071c5108900100",
      "9x12:81c89051171121071c5108900100",
      "9x12:81c89051171121271c5108900100"
    ],
    "w:and": [
      "9x19:0000200005c5878488109122922462448c48916911a0",
      "9x19:0000200005c5878489109122922462448c48916911a0"
    ],
    "d:5": [
      "9x5:fc21c00422e0"
    ],
    "w:SP.": [
      "9x14:39c20408112044310017005000417104",
      "9x14:79c20408112044310017005000417104"
    ],
    "d:4": [
      "9x6:0862928bf08208"
    ]
  },
  "245": {
    "w:You": [
      "9x20:80000440000031128011108511085110851100111030d0",
      "9x20:80000440000031128011108511085110851100911030d0",
      "9x20:80000440000031128091108511085110851100911030d0"
    ],
    "w:have": [
      "9x25:8000004000002c3900d102001881248444807e24402112230088d00300",
      "9x25:8000004000002c3908d102001881248444807e24402112230088d00380",
      "9x25:8000004000002c3908d102001881248444907e24402112230088d00380"
    ],
    "w:acquired": [
      "12x46:000000100004000000000017061c8928c1c2001224808109044892204524112248f9189044892204620112248011686346920c340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c1c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000",
      "12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000"
    ],
    "d:1": [
      "9x3:592492e0"
    ],
    "d:3": [
      "9x4:e1040110c0",
      "9x4:e1060110c0"
    ],
    "d:8": [
      "9x5:746203463060",
      "9x5:746287463060",
      "9x5:746287463070"
    ],
    "w:XP": [
      "9x12:01c89051121121051c5108900100",
      "9x12:01c89051161121051c5108900100",
      "9x12:01c89051161121071c5108900100",
      "9x12:01c89051171121071c5108900100"
    ],
    "w:and": [
      "9x19:0000200005c5838488109122922462448c48916911a0",
      "9x19:0000200005c5878488109122922462448c48916911a0"
    ],
    "d:5": [
      "9x5:fc21c00420e0"
    ],
    "w:SP.": [
      "9x14:39c20408112044310007005000417104",
      "9x14:39c20408112044310017005000417104"
    ],
    "d:4": [
      "9x6:0862928bf08208"
    ]
  }
}
# Visually verified 198 XP / 6 SP masks, 0.63.23 rows 05,14,16.
_XP_06323 = 'eNq9UkFOAzEM/MueKzR2nKyTV1TiAkI9VNlFcAGBVKhU9e94k1QtCAqtgBwcxUnG4/FsOna+S5vuNV0/rrp008U1IylsiUwRjogVRAT17wKiBYcB3eyrX/HYr8XMqt4tX8ZW1lcAVADOLkIHAgOkSiwqIop+ZCvBBs8OUB2sFhqF8xG00Vnmp9X98zhMlIjXElKBAu1h67lHcFkja3Z5wmdDhxKiCWBphngWKunbSLpPB0ZN2xY0OAmRMTrZFWnrsFbbJ4ZDoqqWSz6yRB5bOtZ0SA6sgVSsKw7tUuulT72VVwsOoTV8Na93xAlkDcFmFIwgoafsbWaxECj6Hr7pP3lTFXwYGmIs2vEUfPbaq+gkkDVvQhgRUySbKBTMEcvGNOzaoDgNUNk6sflW6Mv5RYOW5KLJLqY42SaOykjgJ+WMG6RbbGcdy9nephNcih+79GSPUfUY/YLH8j96DE64eGx2mPrGdlwsRUdtV9/4E2zn/th2+Gi77RsI4S7K'
PATTERN=('You','have','acquired',None,'XP','and',None,'SP.')


@lru_cache(maxsize=1)
def historical():
    raw=json.loads(zlib.decompress(base64.b64decode(_HISTORICAL)))
    for threshold,labels in XP_06321.items():
        for label,variants in labels.items():
            raw[threshold].setdefault(label,[]).extend(variants)
    for threshold,labels in json.loads(zlib.decompress(base64.b64decode(_XP_06323))).items():
        for label,variants in labels.items():
            raw[threshold].setdefault(label,[]).extend(variants)
    return {int(t):{k:{(s.split(':')[0],int(s.split(':')[1],16)) for s in v}
                    for k,v in labels.items()} for t,labels in raw.items()}


@lru_cache(maxsize=2)
def word_labels(threshold):
    # Any exact competing label blocks acceptance, including a digit.
    index={}
    for source in (small_xp_library(threshold),verified(threshold),historical()[threshold]):
        for label,variants in source.items():
            for sig in variants:
                index.setdefault(sig,set()).add(label)
    return index


# 0.63.56 final 13:40 evidence rows 01/04: exact native 8 variants.
# Rows 03/05/09 are separate temporal controls, not new labels.
VERIFIED_06356={
    235:{'d:8':('9x5:746287463060','9x5:746287463070')},
    245:{'d:8':('9x5:746203463060','9x5:746283463060'),
         'w:XP':('9x12:01c89051121121051c5108900100',)},
}

# 0.63.57 04:21 bundle row 02: 818 XP / 41 SP. The numeric
# fields already match both thresholds; only exact context words are new.
VERIFIED_06357_0421={
    235:{'w:have':('9x25:8000004000002c3908d102481881248444907e24402112230088d00380',),
         'w:SP.':('9x14:39c20408112044312017005000417104',)},
    245:{'w:have':('9x25:8000004000002c3908d102001881248444807e24402112230088d00300',)},
}

@lru_cache(maxsize=2)
def verified(threshold):
    result={k:{(s.split(':')[0],int(s.split(':')[1],16)) for s in v}
            for k,v in VERIFIED[str(threshold)].items()}
    for k,variants in (*VERIFIED_06356.get(threshold,{}).items(),
                       *VERIFIED_06357_0421.get(threshold,{}).items()):
        result.setdefault(k,set()).update((s.split(':')[0],int(s.split(':')[1],16)) for s in variants)
    return result


@lru_cache(maxsize=2)
def digits(threshold):
    # Preserve competing labels rather than replacing an existing digit.
    table={}
    for d in '0123456789':
        for source in (small_xp_library(threshold),verified(threshold),historical()[threshold]):
            for sig in source.get('d:'+d,()):
                if sig[0].startswith('9x'):
                    table.setdefault(sig,set()).add(d)
    return table


def number(body,table,*,group_text=False):
    """Full-ink segmentation, including exact internally split digits."""
    if body.ndim!=2 or body.shape[0]!=9 or not 1<=body.shape[1]<=70:
        return None
    widths=sorted({int(shape.split('x')[1]) for shape,_ in table})
    out=segment_spellings(body,widths,None,ordered_widths=True,max_gap=4,
                          labels_for=lambda start,stop:table.get(signature(body[:,start:stop]),()))
    if len(out)!=1 or not 1<=len(out[0])<=7:
        return None
    if group_text:return out[0]
    if len(out[0])>1 and out[0][0]=='0':return None
    return int(out[0])


def grouped_number(word,table):
    """Exact comma-separated XP field, with native 2px comma below digit baseline.

    No punctuation is discarded. All lower ink must be the observed comma,
    with blank columns on either side and strict three-digit groups.
    """
    if word.ndim!=2 or word.shape[0]!=12 or not 1<=word.shape[1]<=70:return None
    if not word[9:].any():return number(word[:9],table)
    columns=np.flatnonzero(word[9:].any(0))
    if not 1<=len(columns)<=2:return None
    previous=0;groups=[]
    for x in columns:
        x=int(x)
        if x<=previous or x>=word.shape[1]-1:return None
        if word[:9,x].any() or word[9:,x].tolist()!=[True,True,False]:return None
        if word[:,x-1].any() or word[:,x+1].any():return None
        section=word[:9,previous:x]
        occupied=np.flatnonzero(section.any(0))
        if not len(occupied) or not 1<=x-(previous+int(occupied[-1])+1)<=4:return None
        if previous and not 1<=int(occupied[0])<=4:return None
        if not previous and occupied[0]!=0:return None
        result=number(section[:,occupied[0]:occupied[-1]+1],table,group_text=True)
        if result is None:return None
        groups.append(result);previous=x+1
    section=word[:9,previous:]
    occupied=np.flatnonzero(section.any(0))
    if not len(occupied) or occupied[-1]!=section.shape[1]-1 or not 1<=int(occupied[0])<=4:return None
    result=number(section[:,occupied[0]:],table,group_text=True)
    if result is None:return None
    groups.append(result)
    if not 1<=len(groups[0])<=3 or groups[0][0]=='0' or any(len(g)!=3 for g in groups[1:]):return None
    text=''.join(groups)
    return int(text) if len(text)<=7 else None


def read_mask(mask,threshold,*,padded=False,descender_edge=False):
    if mask.ndim!=2 or not 30<=mask.shape[1]<=2048:
        return None
    if descender_edge:
        # Only the historical 16/17px capture geometry qualifies. Do not
        # invent padding or reconstruct a missing pixel.
        if not padded or mask.shape[0] not in (16,17):return None
        xs=np.flatnonzero(mask.any(0))
        if not len(xs) or np.flatnonzero(mask[-1]).tolist()!=[int(xs[0])+74]:return None
    elif padded:
        if not 14<=mask.shape[0]<=40 or mask[-1].any():return None
    elif mask.shape[0]!=17:return None
    if mask[0].any() or mask[:,0].any() or mask[:,-1].any():return None
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or int(ys[-1]-ys[0])+1!=12:return None
    if not padded and int(ys[0]) not in (4,5):return None
    if descender_edge and (int(ys[0])!=mask.shape[0]-12 or int(ys[-1])!=mask.shape[0]-1):return None
    body=mask[ys[0]:ys[-1]+1]
    spans=parts(body,5)
    if len(spans)!=8 or any(not 5<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):return None
    if descender_edge:
        a,b=spans[2]
        # The single edge pixel must belong to the acquired word, whose
        # complete exact signature is checked below at this threshold.
        if not a<=int(xs[0])+74<b:return None
    data=verified(threshold)
    def exact_word(word,label):
        sig=signature(word)
        key='w:'+label
        if padded:return word_labels(threshold).get(sig)=={key}
        if sig not in data[key]:return False
        return word_labels(threshold).get(sig)=={key}
    values=[]
    for label,(a,b) in zip(PATTERN,spans):
        word=body[:,a:b]
        if label=='acquired':
            if not exact_word(word,label):return None
        else:
            if label is not None:
                if word[9:].any() or not exact_word(word[:9],label):return None
            else:
                # Only the XP field has a witnessed thousands separator.
                if not values:value=grouped_number(word,digits(threshold))
                elif word[9:].any():return None
                else:value=number(word[:9],digits(threshold))
                if value is None:return None
                values.append(value)
    if values[0]<=0:return None
    return tuple(values),int(ys[0]),spans


def recognise(row,*,_mask_for=None):
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or row.shape[0]!=17:return None
    reads=[read_mask(colour_mask(row,'xp',t) if _mask_for is None else _mask_for(t),t) for t in (235,245)]
    return reads[0][0] if reads[0] is not None and reads[0]==reads[1] else None


def recognise_padded(row,*,_mask_for=None):
    """Fully padded Small-font XP line, independent of alignment pitch.

    Unlike the narrow 17px exception, every edge must be blank. Only
    identical complete geometry and numeric values at both thresholds
    authorize a candidate. Never reuse the exception for a cropped row.
    """
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 14<=row.shape[0]<=40:return None
    masks=[colour_mask(row,'xp',t) if _mask_for is None else _mask_for(t) for t in (235,245)]
    reads=[read_mask(mask,t,padded=True) for mask,t in zip(masks,(235,245))]
    if reads[0] is None or reads[1] is None:return None
    if reads[0]==reads[1]:return reads[0][0]
    # Witnessed 0.63.21 geometry: a weak leading pixel of the first XP
    # digit disappears at the higher threshold. Every other word and
    # numeric boundary must be identical; both exact values must agree.
    if row.shape[0]!=19 or np.any(masks[1] & ~masks[0]):return None
    (v1,y1,lo),(v2,y2,hi)=reads
    if v1!=v2 or y1!=y2 or y1!=5 or len(lo)!=8 or len(hi)!=8:return None
    if any(lo[i]!=hi[i] for i in range(8) if i!=3):return None
    a,b=lo[3];c,d=hi[3]
    if c!=a+1 or b!=d or np.count_nonzero(masks[0][:,a])!=1:return None
    if not masks[0][y1+1,a] or masks[1][:,a].any():return None
    return v1


def recognise_descender_edge(row,*,_mask_for=None):
    """Recognise a complete historical XP line touching the lower edge.

    Both masks must contain the same full exact sentence and identical
    geometry. Only the verified acquired descender may touch the edge;
    all other boundary pixels, missing strokes, unknown digits and
    competing labels abstain. This is not a general clipping repair.
    """
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or row.shape[0] not in (16,17):return None
    reads=[read_mask(colour_mask(row,'xp',t) if _mask_for is None else _mask_for(t),t,padded=True,descender_edge=True) for t in (235,245)]
    return reads[0][0] if reads[0] is not None and reads[0]==reads[1] else None


def recognise_fallback(row,*,_mask_for=None):
    """Original exact XP fallback order, with one threshold mask per capture.

    Cache lifetime is one synchronous invocation. No frame identity, global
    mask cache, new geometry exception, or recognition policy is introduced.
    Return the existing successful reader's diagnostic suffix separately.
    """
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 14<=row.shape[0]<=40:
        return None,None
    from chat_native import reward_mask_reader
    mask_for=reward_mask_reader(row,'xp',_make=colour_mask) if _mask_for is None else _mask_for
    height=row.shape[0]
    if height==17:
        result=recognise(row,_mask_for=mask_for)
        if result is not None:return result,'exact17'
    # Padded rows require two blank bottom edges; the reviewed descender
    # exception requires two occupied edges and only 16/17px capture pitch.
    # Once exact17 has had its original priority, neither remaining reader
    # can succeed on mixed edges. Do not run an impossible segmentation.
    if height in (16,17):
        edges=tuple(bool(mask_for(t)[-1].any()) for t in (235,245))
        if edges[0]!=edges[1]:return None,None
        if edges[0]:
            result=recognise_descender_edge(row,_mask_for=mask_for)
            return (result,'exact_descender_edge') if result is not None else (None,None)
    result=recognise_padded(row,_mask_for=mask_for)
    return (result,'exact_padded') if result is not None else (None,None)
