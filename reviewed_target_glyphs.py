"""Provisional target glyph profile from 0.63.55 0902 sample 71 only.

Manually reviewed isolated column runs; 12 observations, 10 distinct
letters per threshold. Touching 'pt' in Captain deliberately omitted.
Other frames from this recording are temporal controls, not independent
enemy names. No whole-name witness, generated glyphs or live authority.
"""
from functools import lru_cache
from immutable_glyph_index import frozen_index
from target_name_geometry import compare_name,audit_name_glyphs,word_candidates as _word_candidates

# Label, width, exact body-height 10 low/high packed bits.
RECORDS=(
    ('O',7,'388a0c1830511c0000','388a0c1830511c0000'),
    ('l',1,'ff00','ff00'),
    ('M',7,'c78ead593260c10000','878e0d593260c10000'),
    ('a',5,'001c17c62f0000','001c13c62d0000'),
    ('h',5,'843d18c6310000','842d18c6310000'),
    ('u',5,'002318c62f0000','002318c62d0000'),
    ('m',7,'0003b4993264c90000','0002b4993264c90000'),
    ('C',5,'3a210841070000','3a210841070000'),
    ('i',1,'bf00','bf00'),
    ('n',5,'003d18c6310000','002d18c6310000'),
)

@lru_cache(maxsize=2)
def target_index(profile,threshold,height):
    if (profile, height)!=('target',10) or threshold not in (160,190):
        raise ValueError('Unsupported target glyph profile')
    additions={}
    for label,width,low,high in RECORDS:
        bits=bytes.fromhex(low if threshold==160 else high)
        additions.setdefault(width,{}).setdefault(bits,set()).add(label)
    return frozen_index({},additions,preserve_existing=False)

def candidate(rgb):
    return compare_name(rgb,target_index)

def coverage(rgb):
    return audit_name_glyphs(rgb,target_index)


def word_candidates(rgb):
    return _word_candidates(rgb,target_index)


# Separate temporal expansion from sample72, never added to the fixed
# sample71 baseline. Same independently labelled enemy, verified isolated
# M/m runs at the original crop positions 23:30 and 53:60.
TEMPORAL_RECORDS=(
    ('M',7,'c78e2d593260c10000','878e0d593260c10000'),
    ('m',7,'0003b4993264c90000','000294993264c90000'),
)

@lru_cache(maxsize=2)
def temporal_index(profile,threshold,height):
    base=target_index(profile,threshold,height)
    additions={}
    for label,width,low,high in TEMPORAL_RECORDS:
        bits=bytes.fromhex(low if threshold==160 else high)
        additions.setdefault(width,{}).setdefault(bits,set()).add(label)
    return frozen_index(base,additions,preserve_existing=False)

def temporal_candidate(rgb):
    return compare_name(rgb,temporal_index)

def temporal_coverage(rgb):
    return audit_name_glyphs(rgb,temporal_index)

def temporal_words(rgb):
    return _word_candidates(rgb,temporal_index)


def analyze_profiles(masks,reason):
    """Offline comparison over one validated pair and common layout."""
    from target_name_geometry import layout_from_masks,analyze_layout
    layout,why=layout_from_masks(masks,reason)
    return (analyze_layout(layout,why,target_index),
            analyze_layout(layout,why,temporal_index))
