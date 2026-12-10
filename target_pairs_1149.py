"""Offline target-only 8px expansion, visually reviewed frames 943/964.

Exact paired crop bytes from 11:49 target-evidence.zip, archive SHA256
abbb76bd50812c3f56834e3b8c7d94c1f315bd2339615fa372840bed13f340d7.
No complete-name matching or target presence/kill authority.
"""
import base64,hashlib,zlib
from functools import lru_cache
import numpy as np
from glyph_core import unpack_mask
from observed_glyph_pairs import build_pair_index
from immutable_glyph_index import frozen_index
from observed_word_cache import read
from target_pairs_06357 import index as baseline_index,name_layout
from target_tracking import clean_target

# Tight native foreground pairs, with independently checked reference names.
FIXTURES=(
    (943,94,"Ol Mahum Guerilla","2714ab135f61551c2233eb981c90bdbc26fa326afb766dbf8dc20bbbc5520f95","eJyzaJZgYmBgsGBgmMQoxJPAwcDACOR6cGho9dm4vOEQlHmpvGDBKpZOIQ8Fly6VxqYmj08qngpzhV9MsuPiVPGYqNIk4qHkKeKhMFHJZRJLoEKnip9Ck03HJw8+myqVfosmHKYr9Om4LAGavhLd9CKo6XK4TTfpuOTBZ1Kk0gsAYGIxzA=="),
    (944,94,"Ol Mahum Guerilla","36cbd31250bc25ce6914fcea349d3c068fe7e940964ce894ee0c75a5c843ffc2","eJyzaJZgYmBgsGBgmMQoxJPAwcDACOR6cGgo9dm4vOEQlHmpvGDBKpZOIQ8Fly6VxqYmj08qngpzhV9MsuPiVPGYqNIk4qHkKeKhMFHJZRJLoEKnip9Ck03HJw8+myqVfosmHKYr9Om4LAGavhLd9CKg6b1A0+Vwm27SccmDz6RIpRcAWMoxtA=="),
    (955,94,"Ol Mahum Guerilla","6b40b95c2aa0c726e2d204227f15decd36ba219a7f62090d1d9da2f99a9984ff","eJyzaJZgYmBgsGBgmMQoxJPAwcDACOR6cGho9dm4vOEQlHmpvGDBKpZOIQ8Fly6VxqYmj08qngpzhV9MsuPiVPGYqNIk4qHkKeKhMFHJZRJLoEKnip9Ck03HJw8+myqVfosmHKYr9Om4LAGavhLd9CKg6b1A0+Vwm27SccmDz6RIpRcAXeIxvA=="),
    (960,94,"Ol Mahum Guerilla","705d6bb0bc87d2805a406cf7c4be97b79fcfcd80ccf2575758e1c29ddb9a6562","eJyzaJZgYmBgsGBgmMQoxJPAwcDACOR6cGgo9dm4vOEQlHmpvGDBKpZOIQ8Fly6VxqYmj08qngpzhV9MsuPiVPGYqNIk4qHkKeKhMFHJZRJLoEKnip9Ck03HJw8+myqVfosmHKYr9Om4LAGavhLd9CKo6XJMOE036bjkwWdSpNILAFoyMbw="),
    (964,77,"Kadif Werewolf","c5e757c461c3b77f32d0ea370218d236eb1879bc3a4c91cc55ba46bdd4407604","eJzrYFBJMmRgYGC0aWBk4ZwAZHFqWFQW+PQVL/KLbVDxZGLpUjLq8uNX8hBZfvHrkqCITiGHFIUOZaVJLh6TmA1ZHGeKTJSzmSDQvvDJcZUOoGEKIMNkgIYxNiAMC0YYZtDkxa7kIcB+8StLkAfQMBWFDkWEYSwTpUyAhikeYVcBAJW+KmY="),
    (965,77,"Kadif Werewolf","541a269650a40067c7e754d7e974a052536f81b7b969c5ae56e86211e096c9ff","eJzrYFBJMmRgYGCUaWBk4ZwAZHFqWFQW+PQVL/KLbVDxZGLpUjLq8uNX8hBZfvErS1BEp5CDmkKHstIkF49JzIYsjjNFJsrZTBBsX/jkuEoH0DAGmGGMDVDDDFz6ghGGGTR5sSt5CLCDDPMAGqai0KGIMIxlopTJBIF2xSPsKgAPLSkB"),
    (967,77,"Kadif Werewolf","82647e376df3105dd002299970f4e285139f5f9f3d71a01b5d53d5f88ca039bf","eJzrYFB5ZMjAwMBo08DIwjkByOLUsKgs8OkrXuQX26DiycTSpbSpy49fyUNk+cWvS4IiOoUc0hQ6lJUmuXhMYjZkcZwpMlHOZoJA+8Inx1U6GFSSGECGyQANY2yAGebSF7wAbphBkxe7kocA+8WvLEEeQMNUFDoUEYaxTJQCGaZ4hF0FABIjK0Y="),
    (973,77,"Kadif Werewolf","bfbbfafb08be6c2197a1b0e22a059dbd36c48695d4bd1ea8779fca27cdd27552","eJzrYFBJMmRgYGCUaWBk4ZwAZHFqWFQW+PQVL/KLbVDxZGLpUjLq8uNX8hBZfvErS1BEp5BDmkKHstIkF49JzIYsjjNFJsrZTBBoX/jkuEoH0DAGmGGMDTDDXPqCF8ANM2jyYlfyEGAHGeYBNExFoUMRZpjDTJaJUiDDFI+wqwAANecphQ=="),
)
# Word-relative explicitly reviewed groups. The ew joined group remains
# indivisible. Blank columns inside M/W are part of the exact glyph.
ANNOTATIONS={
    943:(
        (('O',0,7),('l',8,9)),
        (('M',0,7),('a',9,14),('h',16,21),('u',23,28),('m',30,37)),
        (('G',0,6),('u',7,12),('e',14,19),('r',20,23),('i',24,25),
         ('l',27,28),('l',30,31),('a',33,38)),
    ),
    964:(
        (('K',0,5),('a',7,12),('d',14,19),('i',21,22),('f',23,27)),
        (('W',0,10),('e',11,16),('r',17,20),('ew',21,34),('o',35,40),
         ('l',41,42),('f',43,47)),
    ),
}


def masks(record):
    _,width,_,digest,encoded=record
    raw=zlib.decompress(base64.b64decode(encoded,validate=True))
    if len(raw)!=2*width or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('1149 target foreground integrity')
    # Reconstruct clear margins for the existing geometry policy. These
    # are foreground-only masks, not original RGB or health frames.
    return tuple(np.pad(unpack_mask(raw[i*width:(i+1)*width],8,width),1)
                 for i in (0,1))


def training_records():
    for record in FIXTURES:
        source,_,label,*_=record
        if source not in ANNOTATIONS:continue
        geometry,reason=name_layout(masks(record),'geometry_verified')
        if geometry is None:raise ValueError('Training geometry: '+reason)
        low,high,spans=geometry
        annotations=ANNOTATIONS[source]
        words=label.split()
        if len(spans)!=len(annotations) or len(words)!=len(spans):
            raise ValueError('Training word alignment')
        for (a,b),word,groups in zip(spans,words,annotations):
            if ''.join(g[0] for g in groups)!=word:raise ValueError('Training labels')
            lo,hi=low[:,a:b],high[:,a:b];occupied=np.zeros(b-a,bool)
            for text,x,y in groups:
                if not 0<=x<y<=b-a or occupied[x:y].any():
                    raise ValueError('Training interval overlap')
                if (x and lo[:,x-1].any()) or (y<b-a and lo[:,y].any()):
                    raise ValueError('Training interval cuts ink')
                occupied[x:y]=True
                yield source,(text,8,y-x,np.packbits(lo[:,x:y]).tobytes().hex(),
                              np.packbits(hi[:,x:y]).tobytes().hex())
            if lo[:,~occupied].any() or hi[:,~occupied].any():
                raise ValueError('Unaccounted training ink')


@lru_cache(maxsize=2)
def index(expanded=False):
    base=baseline_index(True,True,True)
    if not expanded:return base
    extra=build_pair_index((record for _,record in training_records()),8,allow_weak_high_edges=True)
    return tuple(frozen_index(a,b,preserve_existing=False) for a,b in zip(base,extra))


def inspect(pair,*,expanded=False,followup=False):
    geometry,reason=name_layout(pair,'geometry_verified')
    if geometry is None:return dict(candidate=None,reason=reason,words=[])
    low,high,spans=geometry;words=[]
    if followup:
        from target_pairs_1149_followup import index as additional_index
        idx=additional_index()
    else:idx=index(expanded)
    for a,b in spans:
        value,why=read(low[:,a:b],high[:,a:b],'target',2,idx,thresholds=(160,190),weak_edges=True)
        words.append(dict(candidate=value,reason=why))
    failure=next((w for w in words if w['candidate'] is None),None)
    if failure is not None:return dict(candidate=None,reason=failure['reason'],words=words)
    result=clean_target(' '.join(w['candidate'] for w in words))
    return dict(candidate=result,reason='candidate' if result else 'grammar',words=words)
