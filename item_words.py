"""Verified Small green item words; no generated glyphs or runtime learning.

Each entry retains its observed pair of 230/250 masks. This initial inventory
is deliberately limited to verified names and singular reward grammar.
"""
import base64,json,zlib
from functools import lru_cache
import numpy as np
from chat_native import parts,signature

DATA='eNrdV01v1DAQ/S97rtCM7STjHIEzBy4IVT1knURd0XaRoKgS4r/zxnayWZpdJRVQyqrduv6YN288Hj9/33zc32/qy8uNfzBUC+HjnH6LZTZCnpmkOPqKfZZa2lw8WkVpFc+s4mHV1cVfQBtXXV1dbK6bb91AskgGKBkwwXqSlsnAQRE2ToJznqrOAMLAvLHwTlpgSXZhxgIdWXDOyawFGsmf8sL9G17IxAsTbZTJBqsNPuuFLPcCW7Pffm12d12bt8eVNbFaS7tMjil92HLZW/ElBRsMullNws+CMcvDsivZFeTR3fvY7bQbmYLZHGczjARr0U2ddZHAEjwONINHJ/FoBi8ALwV9EcNuZOiXMfQRUZ7IcD6itCqikSE29F0XPt00YThvTuqgyZFhp21xlkosDSxlA2QqcuI48TpHUTygqVQw7tHPmGPUVwlqxxuT7EjpCm5YqkRZalmK6UZMzpi0EJMyZjls7B9m6v5LpuEIlV8k0249U8lM+bmZVqkK9/m4MtWAJGe1JEhhGF8wi7qfCv5knMZxSuMpZCssPBpXVz7svrT726F62BoViXLx0nudYiQMSlDFHcvWugYXJWmhRBhQnRD9BiRx06BWoWQVWpEbLBDZ6p0UayrrdRZKKQ2mpqifQgJWRUdIKjcmSHQGSacCSQaknFX/B6vwNFbuZbFyehplUDhRd8YmpI10NuASLSeb5Qwpw6RBRbrUBL5CaNMeeKmYwi1tFfiZebnTvOC28mpW8fLLefFTeankOeKF4vHmGmLyVS4e1tZWRGHwkwWqSlRIHlYvUH4wHGWqijaVujEZVeXAXy2b4mFBWpVWicrvtqlOv+/C7nNXR6/ZPFipe8rBitU6lX6BTgMI/gBX3wkIHALlWeVYFcS4osd/FLsoXqL6i4NWYSFErJsI9WEHxi6QWwc94MxB0whdRmg5D60xeH1zP77QTN1zdEBHBQHkBlkp3EcJjKbvcW8gF7SXesY1FtJr5OxKM7tSIvzbXXO7v2sPmrVPuRq9ldFxtHFkTQClLfVisM0m2uLcRn56bfuxTf7QH0V8dINhv0WbNROGW38BZjVg0kpM+hVzKtWHA1PwkdphTXSSlAcGCp+91iEkQqG5j6MYz/RU8LDxvaGgWY43jL4VtDx4fXaUMSv0/aDsDpon13RgywpsGrFH4bMAO0X2oPJi1fjxExpzrdc='
# Exact word pairs from the visually verified 0.63.17 recipe row.
# The descender in Recipe makes the full line 12 pixels high.
DATA_06317='eNqVlEFv2zAMhf9LzsVAUrRN+TjsvMNuQ5GDK0tYsK7ZYR0KDPvve5Qce8a6oMnBphnxfaT07F+Hz+fnw3h/f4gvQqMRfqp+tcAsRpGZrNtdai7QTIe7f6qoVfG1quPx7vBl+pkv2K4JUBOQFCLZzCRqbMa4JdVIQxZVFchLgKTNYNnSwisK5ApEiwIqrSlQU6BFgVo754cf0+kpz0tL2o/ErtYmI2VqPw7cl2CxpxSSIM0uGRkTYlWEsvasHUWkS0urp7E7gntdzRDJIeCRctA6wFt4vPFs49F/eRDZeKnxEng+7qecTt/zWKdleQk2lnrkvnmyoLFBoMaecUNL4kIZipjWhxmSiXYFT1RTtRApnL3pgEI0rH8dig9zCWoKg9+GvnBeR/sqR/cVbdfRvgfvH59XB8pYuDbg/1oU4YkUzin1QBHGYh1C8ZAK88SpOe9qpewrrVVaxX84Td/OT6vhfBts7dbWxhGTZUkY6YGKCdwsVYuXWMWix3GNKW55bTHaYOjPiPFC2NxM9ybmcGHSbUzfjT3Tp/6Y09fHKeV3y9wdj9Uli+Gx0Lex+UDgV4axB4IROnEjoIXqDj8F9S+EWzwWoQS4hSwBy1jr33gz1A3pb4NPFyxr59s/SPtqgG03sGll88KmPZt37OrIyG1nA/Ub+3j8/Qcq3jM+'
NAMES={
    ('Necklace','of','Wisdom','Chain.'):'Necklace of Wisdom Chain',
    ('Recipe:','Blue','Diamond','Necklace.'):'Recipe: Blue Diamond Necklace',
}
PREFIX=('You','have','obtained')

@lru_cache(maxsize=1)
def word_library():
    raw=json.loads(zlib.decompress(base64.b64decode(DATA)))
    for label,pairs in json.loads(zlib.decompress(base64.b64decode(DATA_06317))).items():
        raw.setdefault(label,[]).extend(pairs)
    lookup={}
    for label,pairs in raw.items():
        for pair in pairs:
            key=tuple((v.split(':')[0],int(v.split(':')[1],16)) for v in pair)
            lookup.setdefault(key,set()).add(label)
    return {key:frozenset(labels) for key,labels in lookup.items()}

def reject(reason):
    from experimental_tahoma import active,count
    if active():count('item_words_'+reason)
    return None

def character_word_pair(low,high,lookup,*,allow_shared=False):
    """Only accept a complete known word, uniquely decoded at both thresholds."""
    from item_glyphs import candidate_spellings
    # Keep the full row baseline, not each letter's ink height.
    reads=[candidate_spellings(low,230),candidate_spellings(high,250)]
    if any(len(r)>1 for r in reads):return None
    if reads[0] and reads[1]:
        if reads[0]!=reads[1]:return None
        label=reads[0][0]
    elif allow_shared:
        from chat_glyphs import decode_word_pair
        label=decode_word_pair(low,high)
        if label is None or any(r and r[0]!=label for r in reads):return None
    else:return None
    known=set().union(*lookup.values()) if lookup else set()
    if label not in known:return None
    # A word known at either individual threshold must not contradict
    # the character reading, even if the complete pair was unseen.
    sigs=(signature(low),signature(high))
    for i,sig in enumerate(sigs):
        alternatives=set().union(*(labels for key,labels in lookup.items() if key[i]==sig))
        if alternatives and alternatives!={label}:return None
    return label

def recognise_item_words(row,*,_mask_for=None):
    """Decode complete exact words, then validate the entire item sequence.

    A singular message has no quantity token. Explicit stack quantities,
    unidentified words, other recipients and unknown items abstain.
    """
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40:
        return reject('geometry')
    from chat_native import green_mask_reader
    mask_for=green_mask_reader(row) if _mask_for is None else _mask_for
    if mask_for is None:
        r,g,b=row.astype(np.int16).transpose(2,0,1)
        masks=[(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120) for t in (230,250)]
    else:masks=[mask_for(t) for t in (230,250)]
    for mask in masks:
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return reject('edge')
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1 not in (9,12):
            return reject('height')
    # Four blank columns can separate words. The two thresholds can
    # shift a boundary by one pixel; compare corresponding complete words.
    layouts=[parts(mask,4) for mask in masks]
    if len(layouts[0])!=len(layouts[1]) or not 4<=len(layouts[0])<=20:
        return reject('spacing')
    if any(not 4<=b-a<=9 for words in layouts for (_,a),(b,_) in zip(words,words[1:])):
        return reject('spacing')
    from experimental_tahoma import active
    shared_enabled=active()
    labels=[];lookup=word_library();adapted=False
    glyph_masks=[]
    for mask in masks:
        ys=np.flatnonzero(mask.any(1));glyph_masks.append(mask[ys[0]:ys[-1]+1])
    for (a,b),(c,d) in zip(*layouts):
        if abs(a-c)>1 or abs(b-d)>1:return reject('spacing')
        key=(signature(masks[0][:,a:b]),signature(masks[1][:,c:d]))
        choices=lookup.get(key,())
        if len(choices)>1:return reject('ambiguous_word')
        if choices:labels.append(next(iter(choices)));continue
        label=character_word_pair(glyph_masks[0][:,a:b],glyph_masks[1][:,c:d],lookup,allow_shared=shared_enabled)
        if label is None:return reject('unknown_word')
        labels.append(label);adapted=True
    if tuple(labels[:3])!=PREFIX:return reject('prefix')
    name=NAMES.get(tuple(labels[3:]))
    if name is None:return reject('unknown_item_or_quantity')
    if adapted:
        from experimental_tahoma import active,count
        if active():count('item_words_character_recovery')
    return name

# Only observed whole-name alternatives. Independent OCR corroborates the
# verified pixel sequence; a quantity, recipient or different name cannot
# be silently discarded. No edit-distance lookup against a catalogue.
OCR_NAMES={
    'Necklace of Wisdom Chain':frozenset((
        'necklace of wisdom chain','necklace of yisdom chain',
        'hecklace of wisdom chain','hercklace of yisdom chain')),
    'Recipe: Blue Diamond Necklace':frozenset((
        'recipe: blue diamond necklace','recipe: blue ciamond necklace',
        'recipe: blue giamiond necklace','recipe: blue ciameond weacklace',
        'recipe: blue ciamiond necklace')),
}

def recover_item_words(row,reads,*,_mask_for=None):
    import re
    if len(reads)!=3:return None
    name=recognise_item_words(row) if _mask_for is None else recognise_item_words(row,_mask_for=_mask_for)
    if name is None:return None
    canonical=name.casefold();names=OCR_NAMES[name]
    observed=[]
    for read in reads:
        normalized=re.sub(r'\s+',' ',read).strip(' .,;:|').casefold()
        match=re.fullmatch(r'you (?:have|haye|heave) obtained (.+)',normalized)
        if match is None or match[1] not in names:return reject('ocr_conflict')
        observed.append(match[1])
    # A crafting material still needs independent correct name evidence.
    # The verified recipe has three observed complete spelling variants.
    if name=='Necklace of Wisdom Chain' and canonical not in observed:
        return reject('ocr_unconfirmed')
    return 'You have obtained '+name+'.'

