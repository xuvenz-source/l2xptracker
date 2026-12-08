"""Offline name-glyph experiment, never an automatic item labeler.

Only explicitly reviewed same-column glyph intervals are accepted.
Original threshold indexes and all live recognition caches stay untouched.
"""
from collections import defaultdict
import re
import numpy as np
from paired_glyphs import profile_index,decode_masks_with_index
from shared_item import _aligned_item_layout,_singular_line
from contextual_words import contextual_details
from item_quantity import claim

def reviewed_name_observations(row,expected,annotations):
    """Return exact 12-row paired glyphs from manually reviewed boundaries.

    annotations maps word positions to (start, stop) pairs, one per
    character. Require complete ink coverage and intact inter-glyph
    spaces at both thresholds. A missing or misplaced interval rejects
    that word; nothing is guessed from the expected spelling.
    """
    layout=_aligned_item_layout(row,'adena')
    if layout is None:return (), 'layout'
    low,high,spans=layout
    if low.shape[0]!=12:return (),'height'
    words=(expected+'.').split()
    if len(spans)!=3+len(words):return (),'word_count'
    observations=[]
    for i,intervals in sorted(annotations.items()):
        if type(i) is not int or not 0<=i<len(words):return (),'annotation'
        word=words[i];a,b=spans[i+3]
        lo,hi=low[:,a:b],high[:,a:b]
        if len(intervals)!=len(word) or not re.fullmatch(r'[A-Za-z]+\.?',word):
            return (),'annotation'
        covered=np.zeros(b-a,bool);previous=None
        for (start,stop),label in zip(intervals,word):
            if (type(start) is not int or type(stop) is not int or not 0<=start<stop<=b-a
                    or (previous is not None and not 1<=start-previous<=3)):
                return (),'annotation'
            previous=stop;covered[start:stop]=True
            pair=(lo[:,start:stop],hi[:,start:stop])
            if not all(m[:,0].any() and m[:,-1].any() for m in pair):
                return (),'boundary'
            observations.append((label,stop-start,*(np.packbits(m).tobytes() for m in pair)))
        if lo[:,~covered].any() or hi[:,~covered].any():
            return (),'uncovered_ink'
    return tuple(observations),'reviewed'


def build_name_overlay(cases,*,base=profile_index):
    """Conflict-free additions, exact 12-row yellow names only.

    cases: (source, row, expected name, manual annotations).
    A known conflicting label at either threshold excludes that
    observation as a pair. Conflicts among proposed shapes exclude all
    affected observations, regardless of how many repeats support them.
    """
    originals={t:base('adena',t,12) for t in (180,195)}
    indexes={t:{w:{k:set(v) for k,v in bucket.items()} for w,bucket in src.items()}
             for t,src in originals.items()}
    observations=[];reviews=[]
    for source,row,name,annotations in cases:
        entries,reason=reviewed_name_observations(row,name,annotations)
        reviews.append(dict(source=source,reason=reason,observations=len(entries)))
        observations.extend((source,*e) for e in entries)
    support=defaultdict(set)
    for source,label,w,lo,hi in observations:
        for t,bits in ((180,lo),(195,hi)):support[t,w,bits].add(label)
    added=defaultdict(set);rejected=0
    for source,label,w,lo,hi in observations:
        keys=((180,lo),(195,hi))
        if any(support[t,w,bits]!={label} or
               (bits in originals[t].get(w,{}) and originals[t][w][bits]!={label})
               for t,bits in keys):
            rejected+=1;continue
        for t,bits in keys:
            if bits not in originals[t].get(w,{}):
                indexes[t].setdefault(w,{})[bits]={label}
                added[t,w,bits,label].add(source)
    return indexes,dict(reviews=reviews,rejected_observations=rejected,
        added=[dict(threshold=t,width=w,packed_hex=bits.hex(),label=label,sources=sorted(sources))
               for (t,w,bits,label),sources in sorted(added.items())])


def compare_name(row,indexes,*,alternate_prefix=False,base=profile_index):
    layout=_aligned_item_layout(row,'adena')
    if layout is None:return None,'layout'
    low,high,spans=layout
    if not 4<=len(spans)<=20:return None,'word_count'
    def lookup(profile,t,h):
        return indexes[t] if profile=='adena' and h==12 else base(profile,t,h)
    words=[]
    for i,(a,b) in enumerate(spans):
        lo,hi=low[:,a:b],high[:,a:b]
        if i<3 and alternate_prefix:value,reason=contextual_details(lo,hi,'adena')
        else:value,reason=decode_masks_with_index(lo,hi,'adena',3,base if i<3 else lookup)
        if value is None:return None,('context_' if i<3 else 'name_')+reason
        words.append(value)
    line=' '.join(words);parsed=claim(line)
    if _singular_line('adena',(line,parsed)) is None:return None,'grammar'
    return parsed[1],'candidate'
