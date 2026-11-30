"""Exact 9-pixel green item character and joined-character groups.

Manually labelled spans of three verified Wisdom Chain rows (v0.63.15).
Masks retain vertical position; no synthetic glyphs, tolerance or runtime
learning. Touching letters are stored together, not guessed apart.
"""
from functools import lru_cache
import numpy as np

GLYPHS={
230:{"Y":[[6,"81108a10410410"]],"o":[[6,"00030286184230"],[6,"00032286184230"]],"u":[[5,"002318c63168"]],"h":[[5,"842d18c63188"]],"a":[[5,"001c10a63168"]],"v":[[6,"00084049000c00"],[6,"00085249230c20"]],"e":[[5,"000c18fe0038"],[5,"000c18fe1038"],[5,"001c18fe1038"]],"bt":[[9,"82412df048a4522904e180"],[9,"82412df048a4522924e180"]],"i":[[1,"bf80"]],"n":[[5,"002d18c63188"]],"d":[[5,"085e18c63168"],[5,"085f18c63168"]],"N":[[6,"c7186986586384"],[6,"c718698658e384"]],"c":[[4,"0030888030"],[4,"0030888830"]],"k":[[5,"842548629288"]],"l":[[1,"ff80"]],"of":[[10,"00c0433c2485214850243100"]],"W":[[9,"0804643298400904c66200"],[10,"84111485294a002208c63100"]],"s":[[5,"001d08382170"],[5,"001d083821f0"]],"om":[[16,"000000003166091185118511851109113111"],[16,"000000003166891185118511851109113111"]],"C":[[5,"3a2108420838"]],".":[[1,"0180"]]},
250:{"Y":[[6,"81100a10410410"]],"o":[[6,"00030086184030"],[6,"00030086184230"],[6,"00030286184230"]],"u":[[5,"002318c63168"]],"h":[[5,"842d18c63188"]],"a":[[5,"001c10a63168"]],"v":[[5,"002004800600"],[6,"00084048000c00"]],"e":[[5,"000c187e0030"],[5,"000c187e0038"]],"bt":[[9,"82412df048a4522904e180"]],"i":[[1,"bf80"]],"n":[[5,"002d18c63188"]],"d":[[5,"084e18c63168"],[5,"085e18c63168"]],"N":[[6,"87186986586384"]],"c":[[4,"0030888030"]],"k":[[5,"842508629288"]],"l":[[1,"ff80"]],"of":[[10,"00c0433c0485214850043100"],[10,"00c0433c2485214850243100"]],"W":[[9,"0804603290400104c60200"],[9,"0804603290400104c62200"]],"s":[[5,"001d08382160"],[5,"001d08382170"]],"om":[[16,"000000003166011185118511851101113111"],[16,"000000003166011185118511851109113111"]],"C":[[5,"3a2108420838"]],".":[[1,"0180"]]}
}

@lru_cache(maxsize=2)
def glyph_index(threshold):
    index={}
    for label,variants in GLYPHS.get(threshold,{}).items():
        for width,bits in variants:
            index.setdefault(width,{}).setdefault(bytes.fromhex(bits),set()).add(label)
    return index

def decode_word(mask,threshold):
    """Return a uniquely segmented exact character sequence, else abstain.

    Each path consumes every ink column. Only observed groups can bridge
    touching letters. Preserve the 9-row coordinate system for punctuation.
    """
    if mask.ndim!=2 or mask.shape[0]!=9 or not 1<=mask.shape[1]<=128:return None
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return None
    index=glyph_index(threshold)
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
                    found.append(label+tail)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    results=paths(0)
    return results[0] if len(results)==1 else None
