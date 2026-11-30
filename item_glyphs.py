"""Exact green item character and joined-character groups.

Manually labelled Wisdom Chain (v0.63.15) and recipe (v0.63.17) spans.
Preserve a 9-row baseline plus three optional descender rows.
Masks retain vertical position; no synthetic glyphs, tolerance or runtime
learning. Touching letters are stored together, not guessed apart.
"""
from functools import lru_cache
import numpy as np

GLYPHS={
230:{"Y":[[6,"81108a10410410"]],"o":[[6,"00030286184230"],[6,"00032286184230"]],"u":[[5,"002318c63168"]],"h":[[5,"842d18c63188"]],"a":[[5,"001c10a63168"]],"v":[[6,"00084049000c00"],[6,"00085249230c20"]],"e":[[5,"000c18fe0038"],[5,"000c18fe1038"],[5,"001c18fe1038"]],"bt":[[9,"82412df048a4522904e180"],[9,"82412df048a4522924e180"]],"i":[[1,"bf80"]],"n":[[5,"002d18c63188"]],"d":[[5,"085e18c63168"],[5,"085f18c63168"]],"N":[[6,"c7186986586384"],[6,"c718698658e384"]],"c":[[4,"0030888030"],[4,"0030888830"]],"k":[[5,"842548629288"]],"l":[[1,"ff80"]],"of":[[10,"00c0433c2485214850243100"]],"W":[[9,"0804643298400904c66200"],[10,"84111485294a002208c63100"]],"s":[[5,"001d08382170"],[5,"001d083821f0"]],"om":[[16,"000000003166091185118511851109113111"],[16,"000000003166891185118511851109113111"]],"C":[[5,"3a2108420838"]],".":[[1,"0180"]]},
250:{"Y":[[6,"81100a10410410"]],"o":[[6,"00030086184030"],[6,"00030086184230"],[6,"00030286184230"]],"u":[[5,"002318c63168"]],"h":[[5,"842d18c63188"]],"a":[[5,"001c10a63168"]],"v":[[5,"002004800600"],[6,"00084048000c00"]],"e":[[5,"000c187e0030"],[5,"000c187e0038"]],"bt":[[9,"82412df048a4522904e180"]],"i":[[1,"bf80"]],"n":[[5,"002d18c63188"]],"d":[[5,"084e18c63168"],[5,"085e18c63168"]],"N":[[6,"87186986586384"]],"c":[[4,"0030888030"]],"k":[[5,"842508629288"]],"l":[[1,"ff80"]],"of":[[10,"00c0433c0485214850043100"],[10,"00c0433c2485214850243100"]],"W":[[9,"0804603290400104c60200"],[9,"0804603290400104c62200"]],"s":[[5,"001d08382160"],[5,"001d08382170"]],"om":[[16,"000000003166011185118511851101113111"],[16,"000000003166011185118511851109113111"]],"C":[[5,"3a2108420838"]],".":[[1,"0180"]]}
}

# Exact, manually labelled spans of v0.63.17 row 04 at 230/250.
# Disconnected ink within a character (e.g. D or m) is kept intact.
# The p descender extends below the common nine-row baseline.
RECIPE_GLYPHS={
    230:{'R':[[6,'f228a0e2492284']],'B':[[6,'f228a0f20860f0']],'D':[[7,'f10a0418306042f0']],'m':[[9,'00002cd1188c4623118880']],':':[[1,'3180']],'o':[[6,'00030286186230']],'v':[[6,'00085249020c00']],'bt':[[9,'82412df048a4522924f180']],'c':[[4,'0030888870']]},
    250:{'R':[[6,'f228a0e2492284']],'B':[[6,'f228a0f20860f0']],'D':[[7,'f10a0418306042f0']],'m':[[9,'00002cd1188c4623118880']],':':[[1,'3180']],'o':[[6,'00030286184030']]},
}
DESCENDER_GLYPHS={230:{'p':[[5,'002d08c632e42100']]},250:{'p':[[5,'002d08c630e42100']]}}
for threshold,labels in RECIPE_GLYPHS.items():
    for label,variants in labels.items():
        GLYPHS[threshold].setdefault(label,[]).extend(variants)

# Historical archive replay: v0.63.3 Charcoal/Healing Potion, v0.63.13
# and v0.63.15 Thread, v0.63.16 Suede, plus additional verified
# necklace/recipe variants. No player names or original backgrounds stored.
# The joined 'ot' spans are kept intact; an isolated t is not inferred.
HISTORICAL_GLYPHS={"230":{"N":[[6,"c71a698658e384"]],"o":[[6,"00032286186230"],[6,"00032286186270"]],"r":[[3,"02c92480"]],"c":[[4,"0038888870"]],"H":[[6,"861861fe186184"]],"P":[[5,"e42318721080"]],"ot":[[10,"0100433c24852148502430c0"]],"v":[[6,"00085049000c00"],[6,"00085049020c00"],[6,"00085049020c20"],[6,"00085049220c00"],[6,"00085249220c00"]],"k":[[5,"842548729288"]],"B":[[6,"f228a0f20861f0"]],"T":[[7,"fe20408102040810"]],"S":[[6,"7a082038304070"]]},"250":{"s":[[5,"001d08302160"]],"r":[[3,"02c92480"]],"H":[[6,"861861fe186184"]],"P":[[5,"e42318721080"]],"ot":[[10,"0100433c04852148500430c0"]],"T":[[7,"fe20408102040810"]],"S":[[6,"3a082030104070"]]}}
HISTORICAL_DESCENDERS={"230":{"g":[[5,"001e18c6316840c0"],[5,"001e18c6316840e0"],[5,"001f18c6316840e0"]],"p":[[5,"002d08c632f42100"]]},"250":{"g":[[5,"000e18c6316840c0"]]}}
for _threshold,_labels in HISTORICAL_GLYPHS.items():
    for _label,_variants in _labels.items():
        GLYPHS[int(_threshold)].setdefault(_label,[]).extend(_variants)
for _threshold,_labels in HISTORICAL_DESCENDERS.items():
    for _label,_variants in _labels.items():
        DESCENDER_GLYPHS[int(_threshold)].setdefault(_label,[]).extend(_variants)

@lru_cache(maxsize=2)
def glyph_index(threshold):
    index={}
    for label,variants in GLYPHS.get(threshold,{}).items():
        for width,bits in variants:
            index.setdefault(width,{}).setdefault(bytes.fromhex(bits),set()).add(label)
    return index

@lru_cache(maxsize=2)
def descender_index(threshold):
    """Extend the same 9-row baseline by three rows, never rescale ink."""
    index={}
    for width,shapes in glyph_index(threshold).items():
        for bits,labels in shapes.items():
            mask=np.unpackbits(np.frombuffer(bits,np.uint8),count=9*width).reshape(9,width)
            key=np.packbits(np.pad(mask,((0,3),(0,0)))).tobytes()
            index.setdefault(width,{}).setdefault(key,set()).update(labels)
    for label,variants in DESCENDER_GLYPHS.get(threshold,{}).items():
        for width,bits in variants:
            index.setdefault(width,{}).setdefault(bytes.fromhex(bits),set()).add(label)
    return index

def candidate_spellings(mask,threshold):
    """Return up to two distinct spellings; distinguish no match from conflict.

    Each path consumes every ink column. Only observed groups can bridge
    touching letters. Preserve the row baseline for punctuation and descenders.
    """
    if mask.ndim!=2 or mask.shape[0] not in (9,12) or not 1<=mask.shape[1]<=128:return ()
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return ()
    index=glyph_index(threshold) if mask.shape[0]==9 else descender_index(threshold)
    @lru_cache(maxsize=None)
    def paths(start):
        if start==end:return ('',)
        found=[]
        for width,shapes in index.items():
            stop=start+width
            if stop>end or not ink[stop-1] or (stop<end and ink[stop]):continue
            labels=shapes.get(np.packbits(mask[:,start:stop]).tobytes(),())
            if not labels:continue
            if stop<end:
                nxt=stop
                while nxt<end and not ink[nxt]:nxt+=1
                if not 1<=nxt-stop<=3:continue
            else:nxt=end
            for label in labels:
                for tail in paths(nxt):
                    candidate=label+tail
                    if candidate in found:continue
                    found.append(candidate)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    return paths(0)


def decode_word(mask,threshold):
    results=candidate_spellings(mask,threshold)
    return results[0] if len(results)==1 else None


def decode_word_pair(low,high):
    """Vocabulary-independent candidate; never authorizes a reward."""
    a,b=decode_word(low,230),decode_word(high,250)
    return a if a is not None and a==b else None
