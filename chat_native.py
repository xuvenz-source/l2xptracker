"""Conservative native reward recognition. No runtime font synthesis or learning."""
import hashlib
import numpy as np
from font_library import CHAT_DATA as DATA,CHAT_HEIGHT as HEIGHT,chat_library as library
THRESHOLDS={'xp':(235,245),'shot':(235,245),'adena':(180,195)}
PATTERNS={'xp':('You','have','acquired',None,'XP','and',None,'SP.'),
          'adena':('You','have','obtained',None,'Adena.'),
          'shot':('Use','Soulshot:','No','Grade.')}

def colour_mask(row,kind,threshold):
    r,g,b=row.astype(np.int16).transpose(2,0,1)
    if kind=='xp':return (r>=threshold)&(b>=threshold)&(g<100)
    if kind=='adena':return (r>=threshold)&(g>=threshold)&(b<100)
    return (r<90)&(g>=120)&(b>=threshold)&(b-r>=120)

def parts(mask,gap):
    xs=np.flatnonzero(mask.any(0))
    return [(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1) if len(g)]

def signature(mask):
    ys=np.flatnonzero(mask.any(1))
    if not len(ys):return None
    mask=mask[ys[0]:ys[-1]+1]
    return (f'{mask.shape[0]}x{mask.shape[1]}',int.from_bytes(np.packbits(mask).tobytes(),'big'))

def matches(sig,variants,tolerance=0):
    return sig is not None and any(sig[0]==shape and (sig[1]^bits).bit_count()<=tolerance for shape,bits in variants)

def recognise_mask(mask,size,kind,threshold,generated=None):
    if mask.ndim!=2 or min(mask.shape)<3 or mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or ys[-1]-ys[0]+1!=HEIGHT[size]+(3 if kind=='xp' else 0):return None
    mask=mask[ys[0]:ys[-1]+1]
    words=parts(mask,4 if size=='Small' else 5);pattern=PATTERNS[kind]
    if len(words)!=len(pattern) or any(not 4<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return None
    lib=library().get(f'{size}:{kind}:{threshold}',{});values=[]
    for label,(a,b) in zip(pattern,words):
        word=mask[:,a:b]
        if label is not None:
            if not matches(signature(word),lib.get('w:'+label,()),0 if kind=='shot' else 2):return None
        else:
            digits=parts(word,1)
            if not 1<=len(digits)<=7 or any(not 1<=b-c<=4 for (_,c),(b,_) in zip(digits,digits[1:])):return None
            text=''
            for left,right in digits:
                sig=signature(word[:,left:right]);choices=[d for d in '0123456789' if matches(sig,lib.get('d:'+d,()))]
                if not choices and generated:
                    from font_library import mask_string
                    ys=np.flatnonzero(word[:,left:right].any(1))
                    if len(ys):
                        shape=mask_string(word[ys[0]:ys[-1]+1,left:right])
                        choices=[d for d in '0123456789' if generated.get(d)==shape]
                if len(choices)!=1:return None
                text+=choices[0]
            if len(text)>1 and text.startswith('0'):return None
            values.append(int(text))
    if values and values[0]<=0:return None
    return tuple(values)

def recognise(row,kind,generated=None):
    if kind not in THRESHOLDS or row.ndim!=3 or row.shape[2]!=3 or not 12<=row.shape[0]<=26:return None
    masks=[colour_mask(row,kind,t) for t in THRESHOLDS[kind]]
    results=[]
    for size in HEIGHT:
        reads=[recognise_mask(m,size,kind,t) if generated is None else recognise_mask(m,size,kind,t,generated.get(size)) for m,t in zip(masks,THRESHOLDS[kind])]
        if reads[0] is not None and reads[0]==reads[1]:results.append(reads[0])
    return results[0] if len(results)==1 else None


# Full Small No Grade Soulshot masks, from four rows in one supplied native
# screenshot. The second brightness threshold has two observed variants.
SMALL_SHOT_MASKS={
    230: frozenset(bytes.fromhex(s) for s in ("8400001c000201000400620001c000080108000080000402000800c400080000100211c30100c448e5833c8108602014e1e18424010200489208812102902040202040884820018851241121400424208e404890108e7c0050a2472242800948410484913e21028000a144814485001090820911224040040000048902881210230202122244013070e03830d23910c320421803c4346872",)),
    250: frozenset(bytes.fromhex(s) for s in ("8400001c000201000400420001c000080108000080000402000800c400080000100211c30100c448e5833c8108600014e0a18424010200089208802102900040202040884820018851241121400424208e404890108c7c0010a2462242800948410484913e21028000a144814485001090820911224000040000008902880210230002122244013060c03830d23110c32042180184346862","8400001c000201000400420001c000080108000080000402000800c400080000100211c30100c448e5833c8108600014e0e18424010200089208802102900040202040884820018851241121400424208e404890108c7c0010a2462242800948410484913e21028000a144814485001090820911224000040000008902880210230002122244013060c03830d23110c32042180184346862",)),
}

# Paired complete-line signatures from visually verified v0.63.6 chat
# rows (16-pixel pitch). Only thresholded glyph masks are retained.
SMALL_SHOT_EVIDENCE_PAIRS=frozenset((
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','50c73a9606aeb2a9055046e1ac3c3c93f8a08d5bac0d11b845e5f8991fdb2e36'),
    ('ec6f9bf2b9d0380a83eb5d1f203847a983443a538dcbc894765420e0b41abc30','a9e91073da4e998da4b25964ccce010a348d6ddc8b542c572df8d7415bc09788'),
    ('ec6f9bf2b9d0380a83eb5d1f203847a983443a538dcbc894765420e0b41abc30','936234426c13526c6af09c7e1051f27c363aeaa584a72b6750981276cfaea01b'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','936234426c13526c6af09c7e1051f27c363aeaa584a72b6750981276cfaea01b'),
    ('780279a6617f97bd977b5b195d6032efd9a4fff63eb255ad3eae64913d6c2432','936234426c13526c6af09c7e1051f27c363aeaa584a72b6750981276cfaea01b'),
    ('faff47f51b72f1aaeeb92930efd58f4e98176b33cc80748b3f86534b10f3c435','50c73a9606aeb2a9055046e1ac3c3c93f8a08d5bac0d11b845e5f8991fdb2e36'),
    ('dbb5d4364efe9a033e1f57fa45aa88eabf205814ba66eb1a07d67904f191334e','1e0192b20c5e35f768c350af2bb0ee2bc066cd92e39337da0563ab547906460b'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','76546300d69b081eb7ecdea1fba5e530eddb42222e55b737e1ae35d682d4ffd9'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','ee2770bef1b06c4a37aa6ab7bcd207e44f4f6098401af093df5e8682a5ef988c'),
    ('45ba2e85f18d17d7a54b3f5cec0872878211f1edd80fdae2dc544e8d084fd4b5','50c73a9606aeb2a9055046e1ac3c3c93f8a08d5bac0d11b845e5f8991fdb2e36'),
    ('ec6f9bf2b9d0380a83eb5d1f203847a983443a538dcbc894765420e0b41abc30','50c73a9606aeb2a9055046e1ac3c3c93f8a08d5bac0d11b845e5f8991fdb2e36'),
))

def recognise_small_shot(row):
    """Exact complete-line match; no fuzzy word or grade substitution."""
    if row.ndim!=3 or row.shape[2]!=3 or not 12<=row.shape[0]<=26:return False
    packed=[];legacy=True
    for threshold,known in SMALL_SHOT_MASKS.items():
        mask=colour_mask(row,'shot',threshold)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return False
        ys,xs=np.where(mask)
        if not len(ys) or ys[-1]-ys[0]<0:return False
        top,bottom=int(ys.min()),int(ys.max())+1
        left,right=int(xs.min()),int(xs.max())+1
        if (bottom-top,right-left)!=(9,135):return False
        bits=np.packbits(mask[top:bottom,left:right]).tobytes()
        packed.append(bits)
        if bits not in known:legacy=False
    return legacy or tuple(hashlib.sha256(bits).hexdigest() for bits in packed) in SMALL_SHOT_EVIDENCE_PAIRS
