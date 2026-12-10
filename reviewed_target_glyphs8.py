"""Reviewed native 8px target glyphs, 0.63.56 final 13:40 UTC bundle.

Training frames 262–274: Ol Mahum Guerilla, visually labelled. Frames
275–281 are temporal controls (same selected name), 282–293 absent
controls. No claim of independent enemy coverage or live authority.
Native 8px masks are never padded into the existing 10px profile.
"""
from functools import lru_cache
from immutable_glyph_index import frozen_index
from target_name_geometry import layout_from_masks,analyze_layout
from target_tracking import target_name_mask_details

RECORDS=(
    ('O',7,'388a0c1830511c','388a0c1830511c'),
    ('l',1,'ff','ff'),
    ('M',7,'c78e2d593260c1','878e0d593060c1'),
    ('a',5,'001c17c62f','001c13c62d'),
    ('h',5,'843d18c631','842d18c631'),
    ('u',5,'002318c62f','002318c62d'),
    ('m',7,'0003b4993264c9','000294993264c9'),
    ('G',6,'3908209e144e','3908208e144e'),
    ('e',5,'001d1fc20f','001d1fc20e'),
    ('r',3,'03c924','02c924'),
    ('i',1,'bf','bf'),
)
# Same recording, earlier frames 263–274 only.
TEMPORAL_RECORDS=(
    ('M',7,'c78e2d593260c1','878e0d593260c1'),
    ('M',7,'c78ead593260c1','878e0d593260c1'),
    ('O',7,'388a0c1830511c','388a0c1830111c'),
    ('O',7,'388a0c1830511c','388a041830511c'),
    ('O',7,'388a0c1830511c','388a041830111c'),
    ('a',5,'001c17c62d','001c13c62d'),
    ('G',6,'3908209e144e','3908209e144e'),
)

@lru_cache(maxsize=2)
def target_index(profile,threshold,height):
    if (profile,height)!=('target',8) or threshold not in (160,190):
        raise ValueError('Unsupported eight-pixel target glyph profile')
    additions={}
    for label,width,low,high in (*RECORDS,*TEMPORAL_RECORDS):
        packed=bytes.fromhex(low if threshold==160 else high)
        additions.setdefault(width,{}).setdefault(packed,set()).add(label)
    return frozen_index({},additions,preserve_existing=False)

def analyze(masks,reason):
    layout,why=layout_from_masks(masks,reason,heights=(8,))
    return analyze_layout(layout,why,target_index)

def candidate(rgb):
    result=analyze(*target_name_mask_details(rgb))
    return result['actual'],result['reason']
