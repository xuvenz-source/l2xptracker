"""Offline target-specific exact native glyph profile.

Uses the shared strict paired segmentation engine. No chat glyphs are
implicitly treated as target evidence. Training requires independent name
labels AND manually verified native group boundaries; no synthetic fonts,
fuzzy repair, runtime learning or live authorization.
"""
import re
from collections import OrderedDict
import numpy as np
from glyph_core import ink_bounds,column_spans
from paired_glyphs import decode_masks_with_index
from target_tracking import target_name_masks,clean_target
from target_name_geometry import layout_from_masks

THRESHOLDS=(160,190)
MAX_SHAPES=1024
MAX_LABEL_BINDINGS=2048
CACHE_LIMIT=128


def prepared_name(rgb):
    masks=target_name_masks(rgb)
    if masks is None:return None
    low,high=masks
    bounds=ink_bounds(low)
    if bounds is None:return None
    top,bottom,left,right=bounds
    # A fixed native baseline is required. Never rescale, pad above, or
    # infer a descender row to fit another profile. The reviewed 10px
    # target geometry is isolated from the older 9/12px research profiles.
    if bottom-top not in (8,9,10,12) or right-left>512:return None
    if bottom-top in (8,10):
        layout,_=layout_from_masks(masks,'geometry_verified',heights=(8,10))
        if layout is None:return None
        return layout[0],layout[1],(top,left)
    low=low[top:bottom,left:right];high=high[top:bottom,left:right]
    if not (high[:,0].any() and high[:,-1].any()):return None
    return low,high,(top,left)


def prepared_key(low,high):
    """Exact native decoder identity, independent of crop position/background.

    Keep shape in the key so identical packed bytes at different geometry
    cannot be confused. No padding, rescaling or cross-profile lookup.
    """
    first=np.packbits(low).tobytes()
    return low.shape,first,first if low is high else np.packbits(high).tobytes()


class TargetGlyphProfile:
    def __init__(self):
        self.index={}
        self.shapes=0
        self.label_bindings=0
        self.saturated=False
        self.cache=OrderedDict()
        self.cache_hits=0

    def lookup(self,profile,threshold,height):
        return self.index.get((threshold,height),{})

    def learn(self,rgb,name,groups):
        """Groups are (label,left,right) in tight native ink coordinates.

        Joined letters are explicitly labelled together. Spaces are only
        allowed across four to nine blank columns; internal gaps <=3.
        No ink may be skipped at either threshold. A malformed example
        is rejected atomically before the profile is changed.
        """
        expected=clean_target(name)
        prepared=prepared_name(rgb)
        if expected is None or expected!=name or prepared is None:
            raise ValueError('Invalid native target training sample')
        low,high,_=prepared;h,w=low.shape
        if not isinstance(groups,(tuple,list)) or not 1<=len(groups)<=64:
            raise ValueError('Invalid target group list')
        previous=0;words=[];additions=[]
        max_word_gap=8 if h in (8,10) else 9
        for i,g in enumerate(groups):
            if not isinstance(g,(tuple,list)) or len(g)!=3:
                raise ValueError('Invalid target glyph group')
            label,start,stop=g
            if (not isinstance(label,str) or not re.fullmatch(r"[A-Za-z0-9'’-]{1,16}",label)
                    or type(start) is not int or type(stop) is not int
                    or not previous<=start<stop<=w or stop-start>128):
                raise ValueError('Invalid target glyph boundaries')
            gap=start-previous
            if (i==0 and gap!=0) or (i and not 1<=gap<=max_word_gap) or low[:,previous:start].any():
                raise ValueError('Unconsumed or invalid target glyph gap')
            # The 8/10px profiles only learn contiguous runs.
            # Legacy 9/12 research profiles retain their original grouping.
            if len(column_spans(np.flatnonzero(low[:,start:stop].any(0)),1 if h in (8,10) else 4))!=1:
                raise ValueError('Glyph group crosses an unsupported blank gap')
            if not high[:,start].any() or not high[:,stop-1].any():
                raise ValueError('Unverified strong glyph boundary')
            if gap>=4:words.append(' ')
            words.append(label)
            for threshold,mask in zip(THRESHOLDS,(low,high)):
                bits=np.packbits(mask[:,start:stop]).tobytes()
                additions.append((threshold,h,stop-start,bits,label))
            previous=stop
        if previous!=w or ''.join(words)!=expected:
            raise ValueError('Groups do not cover independently labelled name')
        return self._commit(additions)

    def learn_words(self,rgb,name,word_groups):
        """Explicitly reviewed complete words of an independently labelled name.

        Use isolated 8/10px research geometry; no built-in 8px labels. Coordinates are tight full-name
        columns, as shown by the review ruler. Every selected word must be
        consumed at both thresholds. Each group must be a continuous
        low-threshold run (joined ink may be explicitly labelled).
        Unselected words teach nothing.
        Validate the entire selection before committing any shapes.
        """
        prepared=prepared_name(rgb)
        if clean_target(name)!=name or not isinstance(name,str) or prepared is None:
            raise ValueError('Invalid native target word training sample')
        low,high,_=prepared
        if low.shape[0] not in (8,10):raise ValueError('Word training requires isolated 8/10px layout')
        spans=column_spans(np.flatnonzero(low.any(0)),4)
        words=name.split(' ')
        if len(words)!=len(spans) or not isinstance(word_groups,dict) or not 1<=len(word_groups)<=len(words):
            raise ValueError('Invalid target word selection')
        additions=[]
        for key,groups in word_groups.items():
            if type(key) is not int or not 0<=key<len(words) or not isinstance(groups,list) or not 1<=len(groups)<=64:
                raise ValueError('Invalid target word group list')
            a,b=spans[key];previous=a;labels=[]
            for group in groups:
                if not isinstance(group,(tuple,list)) or len(group)!=3:
                    raise ValueError('Invalid target word group')
                label,start,stop=group
                if (not isinstance(label,str) or not re.fullmatch(r"[A-Za-z0-9'’-]{1,16}",label)
                        or type(start) is not int or type(stop) is not int
                        or not previous<=start<stop<=b or stop-start>128):
                    raise ValueError('Invalid target word group boundaries')
                gap=start-previous
                if (not labels and gap!=0) or (labels and not 1<=gap<=3) or low[:,previous:start].any():
                    raise ValueError('Unconsumed target word ink')
                if len(column_spans(np.flatnonzero(low[:,start:stop].any(0)),1))!=1:
                    raise ValueError('Word training group crosses blank columns')
                if not high[:,start].any() or not high[:,stop-1].any():
                    raise ValueError('Unverified strong glyph boundary')
                labels.append(label)
                for t,mask in zip(THRESHOLDS,(low,high)):
                    additions.append((t,low.shape[0],stop-start,np.packbits(mask[:,start:stop]).tobytes(),label))
                previous=stop
            if previous!=b or ''.join(labels)!=words[key]:
                raise ValueError('Groups do not cover independently labelled word')
        return self._commit(additions)

    def _commit(self,additions):
        fresh={(t,h,w,b) for t,h,w,b,_ in additions
               if b not in self.lookup(None,t,h).get(w,{})}
        # Distinct shape count alone cannot bound conflicting labels for
        # an already known shape. Count unique bindings before mutation.
        fresh_bindings={(t,h,w,b,label) for t,h,w,b,label in additions
                        if label not in self.lookup(None,t,h).get(w,{}).get(b,())}
        if (self.saturated or self.shapes+len(fresh)>MAX_SHAPES
                or self.label_bindings+len(fresh_bindings)>MAX_LABEL_BINDINGS):
            self.saturated=True
            self.cache.clear()
            return False
        for t,h,w,b,label in additions:
            self.index.setdefault((t,h),{}).setdefault(w,{}).setdefault(b,set()).add(label)
        self.shapes+=len(fresh)
        self.label_bindings+=len(fresh_bindings)
        # Even a duplicate shape can acquire a conflicting label.
        self.cache.clear()
        return True

    def read_details(self,rgb):
        if self.saturated:return None,'profile_saturated'
        prepared=prepared_name(rgb)
        if prepared is None:return None,'geometry'
        low,high,_=prepared
        key=prepared_key(low,high)
        if key in self.cache:
            self.cache_hits+=1;self.cache.move_to_end(key)
            return self.cache[key]
        result=self._decode(low,high)
        self.cache[key]=result
        if len(self.cache)>CACHE_LIMIT:self.cache.popitem(last=False)
        return result

    def _decode(self,low,high):
        xs=np.flatnonzero(low.any(0))
        spans=column_spans(xs,4)
        max_word_gap=8 if low.shape[0] in (8,10) else 9
        if any(b-c>max_word_gap for (_,c),(b,_) in zip(spans,spans[1:])):
            return None,'word_gap'
        words=[]
        for a,b in spans:
            if not 1<=b-a<=128:return None,'geometry'
            word,reason=decode_masks_with_index(low[:,a:b],high[:,a:b],None,3,
                                               self.lookup,thresholds=THRESHOLDS)
            if word is None:return None,reason
            words.append(word)
        name=clean_target(' '.join(words))
        return (name,'verified') if name is not None else (None,'name_grammar')

    def read(self,rgb):
        return self.read_details(rgb)[0]

    def cache_summary(self):
        return dict(entries=len(self.cache),hits=self.cache_hits,limit=CACHE_LIMIT)

    def summary(self):
        conflicts=sum(len(labels)>1 for idx in self.index.values()
                      for bucket in idx.values() for labels in bucket.values())
        return dict(shapes=self.shapes,conflicts=conflicts,saturated=self.saturated)
