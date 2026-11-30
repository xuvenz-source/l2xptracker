"""Native character-status glyphs extracted from verified game crops.

Level badge and white status text have separate templates. Only binary glyph
shapes are retained. Unknown shapes abstain; no approximate matching.
"""
import re
from decimal import Decimal
import numpy as np

# Public aliases retained for existing callers and regression fixtures.
from font_library import TEMPLATES,VARIANTS,mask_string as signature,status_lookup,EXTRA

def recognise_mask(mask,kind,threshold,extra=None):
    # Reject clipped glyphs and extra UI details rather than cropping them away.
    if mask.ndim!=2 or min(mask.shape)<3 or mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
    xs=np.flatnonzero(mask.any(axis=0))
    if not len(xs):return None
    groups=np.split(xs,np.where(np.diff(xs)>1)[0]+1)
    if not 1<=len(groups)<=7:return None
    glyphs=[]
    lookup=status_lookup(kind,threshold)
    # Digit 3 is independently verified in the shared fixed-status library.
    # The XP grammar accepts digits, not the HP/MP slash separator.
    if kind=='percent':
        shape=EXTRA[threshold]['3']
        if shape in lookup and lookup[shape]!='3':return None
        lookup[shape]='3'
    if extra:
        for shape,char in extra.items():
            if shape in lookup and lookup[shape]!=char:return None
            lookup[shape]=char
    for group in groups:
        left,right=int(group[0]),int(group[-1])+1
        part=mask[:,left:right];ys=np.flatnonzero(part.any(axis=1))
        if not len(ys):return None
        top,bottom=int(ys[0]),int(ys[-1])+1
        char=lookup.get(signature(part[top:bottom]))
        if char is None:return None
        glyphs.append((char,left,right,top,bottom))
    text=''.join(g[0] for g in glyphs)
    if kind=='level':
        if not re.fullmatch(r'[1-9][0-9]?',text) or not 1<=int(text)<=75:return None
    elif not re.fullmatch(r'(?:0|[1-9][0-9]{0,2})\.[0-9]{2}%',text):return None
    # All full-height glyphs share a baseline; the dot sits at the bottom.
    tops={g[3] for g in glyphs if g[0]!='.'}
    if len(tops)!=1:return None
    top=next(iter(tops))
    if any((g[3]!=top+7 or g[4]!=top+9) if g[0]=='.' else g[4]!=top+8 for g in glyphs):return None
    for a,b in zip(glyphs,glyphs[1:]):
        gap=b[1]-a[2]
        if not 1<=gap<=(10 if kind=='percent' else 5):return None
    return text

# Near-neutral foreground variants from the 76.15% XP screenshot.
# Keep them isolated from the shared HP/MP and grayscale lookup tables.
FILLED_XP_VARIANTS={
    140:{'0110010/1010100/1010100/0101000/0001010/0010101/0010101/0100011':'%'},
    175:{'11111/10001/00001/00010/00010/00100/00100/00100':'7'},
}

def filled_xp_reads(image,gray):
    # Bright lavender bar pixels can join the white glyphs in grayscale.
    # Only try neutral foreground on a crop with coherent coloured fill.
    r,g,b=np.asarray(image.convert('RGB'),dtype=np.int16).transpose(2,0,1)
    lavender=(r>=80)&(b-r>=10)&(b-g>=10)
    # A partially filled bar can occupy far less than 35% of the crop,
    # yet its bright coloured border still contaminates the gray mask.
    # Accept a coherent 3-row by 4-column patch of lavender, not scattered
    # coloured noise. The two exact neutral glyph reads must still agree.
    broad=np.count_nonzero(lavender.sum(1)>=gray.shape[1]*.35)>=3
    partial=(lavender.shape[0]>=3 and lavender.shape[1]>=4 and
             np.lib.stride_tricks.sliding_window_view(lavender,(3,4)).all(axis=(-2,-1)).any())
    if not (broad or partial):return None
    neutral=(np.maximum(np.maximum(r,g),b)-np.minimum(np.minimum(r,g),b))<=8
    return [recognise_mask((gray>=t)&neutral,'percent',t,FILLED_XP_VARIANTS[t]) for t in TEMPLATES['percent']]

def recognise_status(image,kind):
    """Return a value only if two native-resolution masks agree exactly."""
    if kind not in TEMPLATES:return None
    gray=np.asarray(image.convert('L'))
    if not (9<=gray.shape[0]<=40 and 3<=gray.shape[1]<=100):return None
    reads=[recognise_mask(gray>=t,kind,t) for t in TEMPLATES[kind]]
    if reads[0] is None or reads[0]!=reads[1]:
        if kind!='percent' or len(set(v for v in reads if v is not None))>1:return None
        neutral=filled_xp_reads(image,gray)
        if neutral is None or neutral[0] is None or neutral[0]!=neutral[1]:return None
        if any(v is not None and v!=neutral[0] for v in reads):return None
        reads=neutral
    if kind=='level':return int(reads[0])
    value=Decimal(reads[0][:-1]);return value if 0<=value<=100 else None
