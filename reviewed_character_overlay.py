"""Offline experiments for manually reviewed blue and green character spans.

A reference transcript labels only explicitly reviewed intervals. Never
guess a cut through touching ink, or allow a reference to select a
recognition candidate. No live tracker import or corpus mutation.
"""
from collections import defaultdict
import numpy as np
from paired_glyphs import THRESHOLDS,profile_index,decode_masks_with_index,nested_word_masks
from contextual_words import contextual_details
from shared_consumable import _blue_layout,canonical_candidate
from shared_item import _aligned_item_layout,_singular_line
from item_quantity import claim

def layout(row,profile):
    if profile=='consumable':
        value=_blue_layout(row)
        if value is None:return None
        lo,hi,a,b=value
        return (lo,hi,a) if a==b else None
    if profile=='item':return _aligned_item_layout(row,profile)
    return None

def reviewed_intervals(low,high,word,annotations):
    """Validate explicit partial character positions in one aligned word.

    Each annotation is (character index, first column, exclusive end).
    All interval edges must contain ink in both masks, and adjacent
    columns outside the interval must be blank in both masks. The
    intervening ink may contain other, unannotated characters.
    """
    masks,reason=nested_word_masks(low,high)
    if masks is None:return (),reason
    lo,hi=masks
    if not isinstance(word,str) or not word or not word.isascii():return (),'label'
    if not all(m[:,0].any() and m[:,-1].any() for m in masks):return (),'boundary'
    seen=set();stop=0;previous=-1;observed=[]
    for i,a,b in annotations:
        if (any(type(x) is not int for x in (i,a,b)) or not 0<=i<len(word)
                or i in seen or i<=previous or not stop<=a<b<=lo.shape[1]):
            return (),'annotation'
        if not (word[i].isalpha() or word[i] in ':.-'):return (),'label'
        if not all(m[:,a].any() and m[:,b-1].any() for m in masks):
            return (),'boundary'
        if (a and lo[:,a-1].any()) or (b<lo.shape[1] and lo[:,b].any()):
            return (),'touching_ink'
        if previous>=0 and i==previous+1 and (lo[:,stop:a].any() or not 1<=a-stop<=3):
            return (),'intervening_ink'
        if previous>=0 and i>previous+1 and not lo[:,stop:a].any():
            return (),'intervening_ink'
        if (i==0)!=(a==0) or (i==len(word)-1)!=(b==lo.shape[1]):
            return (),'boundary'
        seen.add(i);previous=i;stop=b
        observed.append((word[i],b-a,*(np.packbits(m[:,a:b]).tobytes() for m in masks)))
    return tuple(observed),'reviewed'

def collect(cases,*,base=profile_index):
    """Copy only affected exact indexes and quarantine conflicting pairs.

    Cases: source, profile, RGB reconstruction, reviewed transcript,
    mapping of word positions to partial annotations. References are
    never passed to the candidate reader.
    """
    observations=[];reviews=[];originals={}
    for source,profile,row,transcript,annotations in cases:
        geometry=layout(row,profile)
        if geometry is None:
            reviews.append(dict(source=source,status='layout',observations=0));continue
        lo,hi,spans=geometry;h=lo.shape[0];words=transcript.split()
        if len(spans)!=len(words):
            reviews.append(dict(source=source,status='word_count',observations=0));continue
        proposed=[];why='reviewed'
        for i,intervals in sorted(annotations.items()):
            if type(i) is not int or not 0<=i<len(words):
                why='annotation';break
            a,b=spans[i]
            result,why=reviewed_intervals(lo[:,a:b],hi[:,a:b],words[i],intervals)
            if why!='reviewed':break
            proposed.extend((source,profile,h,*v) for v in result)
        if why!='reviewed':proposed=[]
        observations.extend(proposed)
        reviews.append(dict(source=source,status=why,observations=len(proposed)))
        for t in THRESHOLDS[profile]:
            key=profile,t,h
            if key not in originals:originals[key]=base(*key)
    indexes={key:{w:{bits:set(labels) for bits,labels in bucket.items()}
                  for w,bucket in index.items()} for key,index in originals.items()}
    support=defaultdict(set)
    for source,p,h,label,w,lo,hi in observations:
        for t,bits in zip(THRESHOLDS[p],(lo,hi)):support[p,t,h,w,bits].add(label)
    added=defaultdict(set);rejected=0
    for source,p,h,label,w,lo,hi in observations:
        keys=[(p,t,h,w,bits) for t,bits in zip(THRESHOLDS[p],(lo,hi))]
        if any(support[key]!={label} or
               (bits in originals[p,t,h].get(w,{}) and originals[p,t,h][w][bits]!={label})
               for key in keys for p,t,h,w,bits in (key,)):
            rejected+=1;continue
        for p,t,h,w,bits in keys:
            if bits not in originals[p,t,h].get(w,{}):
                indexes[p,t,h].setdefault(w,{})[bits]={label}
                added[p,t,h,w,bits,label].add(source)
    return indexes,dict(reviews=reviews,rejected_observations=rejected,
        added=[dict(profile=p,threshold=t,height=h,width=w,packed_hex=bits.hex(),
                    label=label,sources=sorted(sources))
               for (p,t,h,w,bits,label),sources in sorted(added.items())])

def compare(row,profile,indexes,*,base=profile_index):
    """Original strict grammar; green acquisition prefix stays baseline-only."""
    geometry=layout(row,profile)
    if geometry is None:return None,'layout'
    lo,hi,spans=geometry
    def lookup(p,t,h):
        key=p,t,h
        return indexes[key] if key in indexes else base(*key)
    words=[]
    for i,(a,b) in enumerate(spans):
        if profile=='item' and i<3:
            value,reason=contextual_details(lo[:,a:b],hi[:,a:b],profile)
        else:
            # Blue Use prefix remains baseline-only as well.
            provider=base if profile=='consumable' and i==0 else lookup
            value,reason=decode_masks_with_index(lo[:,a:b],hi[:,a:b],profile,3,provider)
        if value is None:
            return None,('context_' if i<3 else 'name_')+reason if profile=='item' else reason
        words.append(value)
    line=' '.join(words)
    if profile=='consumable':
        candidate=canonical_candidate(line)
    else:
        parsed=claim(line)
        candidate=parsed[1] if _singular_line(profile,(line,parsed)) is not None else None
    return candidate,'candidate' if candidate is not None else 'grammar'
