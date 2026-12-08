"""Conservative native reward recognition. No runtime font synthesis or learning."""
import hashlib
from functools import lru_cache
import numpy as np
from glyph_core import column_spans,ink_bounds
from font_library import CHAT_DATA as DATA,CHAT_HEIGHT as HEIGHT,chat_library as library
THRESHOLDS={'xp':(235,245),'shot':(235,245),'adena':(180,195)}
PATTERNS={'xp':('You','have','acquired',None,'XP','and',None,'SP.'),
          'adena':('You','have','obtained',None,'Adena.'),
          'shot':('Use','Soulshot:','No','Grade.')}

def colour_mask(row,kind,threshold):
    # At calibrated blue thresholds, r<=89 and b>=209 already imply
    # b-r>=120. Avoid a signed RGB copy and subtraction on uint8 rows.
    # Other dtypes and lower thresholds retain the original arithmetic.
    if row.dtype==np.uint8 and kind=='shot' and threshold>=209:
        r,g,b=row.transpose(2,0,1)
        return (r<90)&(g>=120)&(b>=threshold)
    # Red/yellow comparisons also need no signed arithmetic on bytes.
    channels=row if row.dtype==np.uint8 and kind in ('xp','adena') else row.astype(np.int16)
    r,g,b=channels.transpose(2,0,1)
    if kind=='xp':return (r>=threshold)&(b>=threshold)&(g<100)
    if kind=='adena':return (r>=threshold)&(g>=threshold)&(b<100)
    return (r<90)&(g>=120)&(b>=threshold)&(b-r>=120)

def reward_mask_reader(row,kind,*,_make=None):
    """Lazy inclusive native masks, scoped to one immutable captured row.

    Large numeric >175/>180 becomes >=176/>=181 only for uint8.
    Callers retain their unusual-dtype path. No OCR result is cached.
    """
    allowed={'shot':(230,235,245,250,255),'xp':(176,181,235,245),
             'adena':(176,180,181,195)}
    if kind not in allowed:raise ValueError('Unsupported reward mask profile')
    cache={}
    def read(threshold):
        if threshold not in allowed[kind]:raise ValueError('Unsupported reward threshold')
        if threshold not in cache:
            # Calibrated masks share fixed channel exclusions. A lower
            # mask already proves those constraints; stronger brightness
            # cutoffs imply the same blue contrast guard.
            if row.dtype==np.uint8 and _make is None:
                lower=max((t for t in cache if t<threshold),default=None)
                if lower is None:cache[threshold]=colour_mask(row,kind,threshold)
                elif kind=='shot':cache[threshold]=cache[lower]&(row[:,:,2]>=threshold)
                else:
                    # Lower XP/Adena witnesses already prove the fixed
                    # channel exclusion. Only the two brightness bounds
                    # can become false at a stronger threshold.
                    channel=2 if kind=='xp' else 1
                    mask=(row[:,:,0]>=threshold)&(row[:,:,channel]>=threshold)
                    mask &= cache[lower]
                    cache[threshold]=mask
            else:
                cache[threshold]=(colour_mask(row,kind,threshold) if _make is None
                                  else _make(row,kind,threshold))
        return cache[threshold]
    return read


def green_mask_reader(row):
    """Shared green witnesses for ordinary captured uint8 RGB rows only.

    At g>=230, r,b<=89 implies both green contrasts are >=141.
    All existing strict and simple green witness masks are equivalent.
    Sweeper's wider hue is deliberately excluded. Unusual input dtypes
    retain their historical caller-specific policies.
    """
    if row.dtype!=np.uint8:return None
    cache={}
    def read(threshold):
        if threshold not in (230,250):raise ValueError('Unsupported green threshold')
        if threshold not in cache:
            r,g,b=row.transpose(2,0,1)
            # Within this immutable row the stronger mask is exactly the
            # lower mask intersected with the stronger green threshold.
            # A high-first caller still builds only the requested mask.
            if threshold==250 and 230 in cache:
                cache[threshold]=cache[230]&(g>=250)
            else:cache[threshold]=(g>=threshold)&(r<90)&(b<90)
        return cache[threshold]
    return read


def shot_mask_reader(row):
    """Compatibility entry point for the five calibrated blue masks."""
    return reward_mask_reader(row,'shot')


def parts(mask,gap):
    return column_spans(np.flatnonzero(mask.any(0)),gap)

def signature(mask):
    ys=np.flatnonzero(mask.any(1))
    if not len(ys):return None
    mask=mask[ys[0]:ys[-1]+1]
    return (f'{mask.shape[0]}x{mask.shape[1]}',int.from_bytes(np.packbits(mask).tobytes(),'big'))

def matches(sig,variants,tolerance=0):
    return sig is not None and any(sig[0]==shape and (sig[1]^bits).bit_count()<=tolerance for shape,bits in variants)

@lru_cache(maxsize=32)
def _digit_index(variants):
    """Exact per-profile reverse index; keep every conflicting label."""
    index={}
    for char,shapes in zip('0123456789',variants):
        for sig in shapes:
            index.setdefault(sig,set()).add(char)
    return {sig:tuple(sorted(chars)) for sig,chars in index.items()}


def digit_choices(lib):
    # Content is the key: a replaced calibration table cannot reuse a
    # stale index. Duplicate observations of one digit are not ambiguity.
    return _digit_index(tuple(tuple(lib.get('d:'+d,())) for d in '0123456789'))


def digit_cache_summary():
    info=_digit_index.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)


def recognise_mask(mask,size,kind,threshold,generated=None):
    if mask.ndim!=2 or min(mask.shape)<3 or mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or ys[-1]-ys[0]+1!=HEIGHT[size]+(3 if kind=='xp' else 0):return None
    mask=mask[ys[0]:ys[-1]+1]
    words=parts(mask,4 if size=='Small' else 5);pattern=PATTERNS[kind]
    if len(words)!=len(pattern) or any(not 4<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return None
    lib=library().get(f'{size}:{kind}:{threshold}',{});values=[];index=None
    for label,(a,b) in zip(pattern,words):
        word=mask[:,a:b]
        if label is not None:
            if not matches(signature(word),lib.get('w:'+label,()),0 if kind=='shot' else 2):return None
        else:
            digits=parts(word,1)
            if not 1<=len(digits)<=7 or any(not 1<=b-c<=4 for (_,c),(b,_) in zip(digits,digits[1:])):return None
            if index is None:index=digit_choices(lib)
            text=''
            for left,right in digits:
                sig=signature(word[:,left:right]);choices=index.get(sig,())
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

def recognise(row,kind,generated=None,*,_mask_for=None):
    if kind not in THRESHOLDS or row.ndim!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40:return None
    low_t,high_t=THRESHOLDS[kind]
    mask_for=(lambda t:colour_mask(row,kind,t)) if _mask_for is None else _mask_for
    low=mask_for(low_t);high=None
    results=[]
    for size in HEIGHT:
        def read(mask,threshold):
            return recognise_mask(mask,size,kind,threshold) if generated is None else recognise_mask(mask,size,kind,threshold,generated.get(size))
        first=read(low,low_t)
        # A failed first threshold cannot produce a verified result for
        # this size. Build the second mask only when a size needs it.
        if first is None:continue
        if high is None:high=mask_for(high_t)
        if first==read(high,high_t):results.append(first)
        # A second verified size is already ambiguous, even if identical.
        if len(results)>1:return None
    return results[0] if results else None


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

# Additional exact pairs at 230/255 (rather than 230/250). The
# saturated blue cores were more consistent in the v0.63.8 archive.
# No fuzzy tolerance and no combining independently learned masks.
SHOT_SATURATED_PAIRS=frozenset((
    ('45ba2e85f18d17d7a54b3f5cec0872878211f1edd80fdae2dc544e8d084fd4b5','509b778697bce2cfdee22f7ec77117c31097d101abd63a5699c006117a9b01bc'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','509b778697bce2cfdee22f7ec77117c31097d101abd63a5699c006117a9b01bc'),
    ('6e1d8b14803da40eaf0d18ee263dadf6e150a1f78e7f0ce5fe528bd3dc58788a','509b778697bce2cfdee22f7ec77117c31097d101abd63a5699c006117a9b01bc'),
    ('7db5a7a43471b84410e6d0aaf054379c20575f2e1cd20ac426c96bbb1aeeb899','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('45ba2e85f18d17d7a54b3f5cec0872878211f1edd80fdae2dc544e8d084fd4b5','54a5a20b1c6691dd8664cc6a09ddc2bfcb3858b11c70b599aadc43f9a6d5e17f'),
    ('45ba2e85f18d17d7a54b3f5cec0872878211f1edd80fdae2dc544e8d084fd4b5','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('5b79e3196c23d7541768994ac9a704f11c35f2cb5f809be3a47758a44b96cc66','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('6e1d8b14803da40eaf0d18ee263dadf6e150a1f78e7f0ce5fe528bd3dc58788a','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('f35991ca45277a21d4c97c22b612b035cc8acb645d38535a9a5bdd3c80003722','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('ec6f9bf2b9d0380a83eb5d1f203847a983443a538dcbc894765420e0b41abc30','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('7db5a7a43471b84410e6d0aaf054379c20575f2e1cd20ac426c96bbb1aeeb899','509b778697bce2cfdee22f7ec77117c31097d101abd63a5699c006117a9b01bc'),
    ('1d0583407bc24d627df585f4c7d093e1293ce1b5b169edb12a33bb175bb8fcee','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('4cdbe52e5e0aee9692b259d64d33c949bbec46898b5af40b1054373332bd7978','54a5a20b1c6691dd8664cc6a09ddc2bfcb3858b11c70b599aadc43f9a6d5e17f'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','20e512892beb1683335784611a6a262962b2982f4e64aad863a8e0953a717b8b'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','2f40315222216335a7752548d241955761761dd95b27db79ca64bbe530aaabb8'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','54a5a20b1c6691dd8664cc6a09ddc2bfcb3858b11c70b599aadc43f9a6d5e17f'),
    ('6a58f03a000b01f3c052037bd95537db65a5710282270716f7d1885c8b785c99','e1338bd90be96ead0c9e02029f93bb942719096ad8ed33f203cff344e000e452'),
))

WISDOM_CHAIN_PAIRS=frozenset((
    ('888b0ff19479e198e5dd30197ba9c01944ffb82dd0f0483f2febcbe3168ef957','761f44bd546c747bc7b6e9b5c33c901a92ae8496bde994298e2a1b33bf7c5bd5'),
    ('d8e5c6d6a08da9760cd55df87ee89f43a7d47369fa5f692a0d523e0660a4816f','761f44bd546c747bc7b6e9b5c33c901a92ae8496bde994298e2a1b33bf7c5bd5'),
    ('6dfb49e87eaee1308be71d81efab37d27eb904357a384c369cd83f37e6d2618c','761f44bd546c747bc7b6e9b5c33c901a92ae8496bde994298e2a1b33bf7c5bd5'),
    ('0579bab2334a7c24cb4d8b4984b2cf8446ddb49605901fa61b6b0f6915f991e9','3923237cc4fd9625a0503104aa19e359eea9c74511a4a5b41bad8e38890ff159'),
    ('7bd29c0166b176de862644af70c7952353975eef38c8d7500a5bb276a01c9dbe','ceaa0d6d479305306962e0ca3ad2185fc31e2a39d06a746ec1db490d5160794b'),
))

def complete_mask_pair(masks,shape):
    pair=[]
    bounds=None
    for mask in masks:
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
        current=ink_bounds(mask)
        if current is None:return None
        top,bottom,left,right=current
        if (bottom-top,right-left)!=shape:return None
        current=(top,bottom,left,right)
        if bounds is not None and current!=bounds:return None
        bounds=current
        pair.append(hashlib.sha256(np.packbits(mask[top:bottom,left:right]).tobytes()).hexdigest())
    return tuple(pair)

WISDOM_NECKLACE_PAIRS=frozenset((
    ('7604a18975ce63071598a46914314469b53af2512fdb70be53a867ec4312cf45','45612f2581cfaca72e28cb1358402edeb42247529c26a41b33e9bbd42de35e03'),
))

BLUE_DIAMOND_RECIPE_PAIRS=frozenset((
    ('7bdab36e9a1628653617ce4465650793650a6663beb28bb817e45a6345e8f853','5284044c9a720062bc0534e8a20b9e60a920ee468b5db80643c8d98deedfcaf2'),
))

def recognise_blue_diamond_recipe(row,*,_mask_for=None):
    """Exact complete green one-recipe line, including its Recipe prefix."""
    if getattr(row,'ndim',None)!=3 or not 14<=row.shape[0]<=40 or row.shape[2]!=3:return False
    mask_for=green_mask_reader(row) if _mask_for is None else _mask_for
    if mask_for is None:
        r,g,b=row.astype(np.int16).transpose(2,0,1)
        masks=[(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120) for t in (230,250)]
    else:masks=[mask_for(t) for t in (230,250)]
    return complete_mask_pair(masks,(12,286)) in BLUE_DIAMOND_RECIPE_PAIRS

def recognise_wisdom_necklace(row,*,_mask_for=None):
    """Verify the necklace itself, not its crafting material."""
    if getattr(row,'ndim',None)!=3 or not 11<=row.shape[0]<=40 or row.shape[2]!=3:return False
    mask_for=green_mask_reader(row) if _mask_for is None else _mask_for
    if mask_for is None:
        r,g,b=row.astype(np.int16).transpose(2,0,1)
        masks=[(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120) for t in (230,250)]
    else:masks=[mask_for(t) for t in (230,250)]
    return complete_mask_pair(masks,(9,224)) in WISDOM_NECKLACE_PAIRS

def recognise_wisdom_chain(row,*,_mask_for=None):
    """Verify the complete one-item green message; no fuzzy item matching."""
    if getattr(row,'ndim',None)!=3 or not 11<=row.shape[0]<=40 or row.shape[2]!=3:return False
    mask_for=green_mask_reader(row) if _mask_for is None else _mask_for
    if mask_for is None:
        r,g,b=row.astype(np.int16).transpose(2,0,1)
        masks=[(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120) for t in (230,250)]
    else:masks=[mask_for(t) for t in (230,250)]
    return complete_mask_pair(masks,(9,260)) in WISDOM_CHAIN_PAIRS

# Paired exact word masks from five verified v0.63.12 No Grade lines.
# Each word must match its observed pair, including the grade token.
SHOT_WORD_PAIRS={
'Use':[
('9x19:840010800211c3424018482308e7e1028400403070e0','9x19:840010800211c3424018482108c7e1028000403060c0'),
('9x19:840010800211c3424018482308e7e1028400407070e0','9x19:840010800211c3424018482108c7e1028000403060c0'),
('9x19:840010800211c3424018482308e7e1028400407070e0','9x19:840010800211c3424018482108c7e1028400403060c0'),
('9x19:840010800211c3424018482308e7e1028440403070e0','9x19:840010800211c3424018482108c7e1028000403060c0')],
'Soulshot:':[
('9x50:380004020008200001008002080622472c19e6004892088121310a248224280142891c890a0050a240a242800048902881217061a472218640','9x50:380004020008200001008002080622472c19e6000892088021310a2482242800428918890a0050a240a242800008902880217061a462218640'),
('9x50:780004020008200001008002080622472c19e6004892088121310a248224280142891c890a0050a240a242800048902881217061a472218640','9x50:380004020008200001008002080622472c19e6000892088021310a2482242800428918890a0050a240a242800008902880217061a462218640')],
'No':[
('9x14:c4031008432902848652184863028430','9x14:84031008432900848652184863008430'),
('9x14:c403100843290284865218c863028430','9x14:84031008432900848652184863008430')],
'Grade.':[
('9x35:1c0000800800001002014e1e184020204088e40489010484913e2091122402122244013c43468720','9x35:1c0000800800001000014e0a184020204088e40489010484913e2091122402122244011843468620'),
('9x35:1c0000800800001002014e1e184020204088e40489110484913e2091122402122244013c43468720','9x35:180000800800001000014e0a184020204088e40489010484913e2091122402122244011843468620'),
('9x35:1c0000800800001002014e1e184020204088e40489110484913e2091122402122244013c43468720','9x35:1c0000800800001000014e0a184020204088e40489010484913e2091122402122244011843468620')],
}
def shot_signature(value):
    shape,bits=value.split(':')
    return shape,int(bits,16)
# Verified paired word variants from the final v0.63.15 evidence.
# Merge independent words rather than memorizing another five full lines.
import base64,json,zlib
_SHOT_06315='eNrlUsFKxDAQ/ZeeF3kzmaaT/oA3L+Jp6aHEgAdhwVUQxH93JmkRV1FWXD0I7bSZzLz35iVP3dW+dON226VHSqMKQFCAiXIQFpCKsqXKUAjs+4KAAQXd5que3HrQeiIyumlzFNNwOqbwazOFn5tp2nSXu4fb/c3uflxOrccYWhFbVA8GWBEtRGYZOFMq0Uo0WU6JKRBmNhoWIyALibImzEDvG/42Zkty7RgQaTYoJo3S1B/BjMaMA2ZUZv2IGY0ZK3Ncmd2Di916ZWXM5o6zSmDvEI09u4Ux+CosRosb/VqHN3WodQ58fjdfl7MFPPQj5SqlPnU4NrcKFWu0X7bRVYu4TUQWJVEoDFvYfCad7WMHGrIEiTpwE+O4eoALx8X8Hhef4Fq140Ze7+ApFed/qjj/ueLyfY+n5xftXkfm'
for _label,_pairs in json.loads(zlib.decompress(base64.b64decode(_SHOT_06315))).items():
    SHOT_WORD_PAIRS[_label].extend(_pairs)
SHOT_WORD_LIBRARY={k:frozenset(tuple(shot_signature(v) for v in pair) for pair in pairs) for k,pairs in SHOT_WORD_PAIRS.items()}

def recognise_shot_words(row,*,_mask_for=None):
    if row.ndim!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40:return False
    mask_for=shot_mask_reader(row) if _mask_for is None else _mask_for
    masks=[mask_for(t) for t in (230,255)]
    groups=[parts(mask,5) for mask in masks]
    if groups[0]!=groups[1] or len(groups[0])!=4:return False
    words=groups[0]
    if any(not 5<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return False
    if any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in masks):return False
    for mask in masks:
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or ys[-1]-ys[0]+1!=9:return False
    return all(tuple(signature(m[:,a:b]) for m in masks) in SHOT_WORD_LIBRARY[label]
               for label,(a,b) in zip(PATTERNS['shot'],words))

def recognise_small_shot(row,*,_mask_for=None):
    """Exact complete-line match; no fuzzy word or grade substitution."""
    if row.ndim!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40:return False
    mask_for=shot_mask_reader(row) if _mask_for is None else _mask_for
    packed=[];legacy=True
    for threshold,known in SMALL_SHOT_MASKS.items():
        mask=mask_for(threshold)
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return False
        bounds=ink_bounds(mask)
        if bounds is None:return False
        top,bottom,left,right=bounds
        # Full-line width belongs to the legacy mask verifier only.
        # The independent exact-word path validates its own spacing.
        if (bottom-top,right-left)!=(9,135):return recognise_shot_words(row,_mask_for=mask_for)
        bits=np.packbits(mask[top:bottom,left:right]).tobytes()
        packed.append(bits)
        if bits not in known:legacy=False
    return legacy or tuple(hashlib.sha256(bits).hexdigest() for bits in packed) in SMALL_SHOT_EVIDENCE_PAIRS or (11<=row.shape[0]<=40 and complete_mask_pair([mask_for(t) for t in (230,255)],(9,135)) in SHOT_SATURATED_PAIRS) or recognise_shot_words(row,_mask_for=mask_for)
