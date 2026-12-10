"""Exact, colour-independent candidate glyph decoder.

Native shapes from five system colour profiles and white chat calibration. Colour isolation is upstream; no
resizing or automatic reward authorization. A nine-row body can be padded
below for a twelve-row line, preserving the baseline.
"""
import base64
import json
import zlib
from functools import lru_cache

import numpy as np
from glyph_core import add_variants, distinct_spellings, unpack_mask
from immutable_glyph_index import frozen_index

from chat_glyph_data import DATA, WHITE_CALIBRATION, XP_06319, ARROW_SHOT_06319, YELLOW_06321, LOOT_06325, GLYPHS_06344, GLYPHS_06344_EXTENDED


@lru_cache(maxsize=1)
def inventory():
    data = json.loads(zlib.decompress(base64.b64decode(DATA)))
    for threshold,labels in XP_06319.items():
        for label,variants in labels.items():
            data['xp'][threshold].setdefault(label,[]).extend(variants)
    for profile,thresholds in ARROW_SHOT_06319.items():
        for threshold,labels in thresholds.items():
            for label,variants in labels.items():
                data[profile][threshold].setdefault(label,[]).extend(variants)
    for threshold,labels in YELLOW_06321.items():
        for label,variants in labels.items():
            data['adena'][threshold].setdefault(label,[]).extend(variants)
    for profile,thresholds in json.loads(zlib.decompress(base64.b64decode(LOOT_06325))).items():
        for threshold,labels in thresholds.items():
            for label,variants in labels.items():
                data[profile][threshold].setdefault(label,[]).extend(variants)
    thresholds={'item':('230','250'),'consumable':('230','250'),'xp':('235','245'),'adena':('180','195')}
    for _,profile,label,h,w,low,high in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED):
        for threshold,bits in zip(thresholds[profile],(low,high)):
            variants=data[profile][threshold].setdefault(label,[])
            record=[h,w,bits]
            if record not in variants:variants.append(record)
    data['white'] = WHITE_CALIBRATION
    return data


@lru_cache(maxsize=12)
def glyph_index(height, exclude_profile=None):
    index = {}
    for profile, thresholds in inventory().items():
        if profile == exclude_profile:
            continue
        for labels in thresholds.values():
            add_variants(index,labels,height)
    return frozen_index({},index,preserve_existing=False)


def decode_word(mask, *, exclude_profile=None):
    """Decode a complete word only when exactly one distinct spelling exists."""
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 2 or mask.shape[0] not in (9, 12) or not 1 <= mask.shape[1] <= 128:
        return None
    height, width = mask.shape
    return _decode_packed(height, width, np.packbits(mask).tobytes(), exclude_profile)


@lru_cache(maxsize=2048)
def _decode_packed(height, width, bits, exclude_profile):
    # The corpus is immutable for the life of the process. Cache only exact
    # packed foreground masks and candidates (including abstentions), never
    # complete RGB rows or session events. Shape and source exclusion are
    # part of the key. Nothing is persisted or exported.
    mask = unpack_mask(bits,height,width)
    result=distinct_spellings(mask,glyph_index(height,exclude_profile),ordered_widths=True)
    return result[0] if len(result)==1 else None


def decode_word_pair(low, high, *, exclude_profile=None):
    a = decode_word(low, exclude_profile=exclude_profile)
    if a is None:
        return None
    b = decode_word(high, exclude_profile=exclude_profile)
    return a if a == b else None


def reward_candidate(row, kind, *, _mask_for=None):
    """Comparison-only XP/Adena candidate. Never records a reward."""
    import re
    from chat_native import colour_mask, column_spans

    if kind not in ('xp', 'adena') or getattr(row, 'ndim', None) != 3:
        return None
    if row.shape[2] != 3 or not 11 <= row.shape[0] <= 40:
        return None
    thresholds = (235, 245) if kind == 'xp' else (180, 195)
    pattern = (r'You have acquired ([1-9][0-9]{0,6}) XP and (0|[1-9][0-9]{0,6}) SP\.'
               if kind == 'xp' else
               r'You have (?:earned|obtained) ([1-9][0-9]{0,6}) Adena\.')
    reads = []
    for threshold in thresholds:
        mask = colour_mask(row, kind, threshold) if _mask_for is None else _mask_for(threshold)
        if mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any():
            return None
        ys = np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1 != (12 if kind == 'xp' else 9):
            return None
        mask = mask[ys[0]:ys[-1]+1]
        layouts = []
        xs=np.flatnonzero(mask.any(0));differences=np.diff(xs)
        for gap in (4, 5):
            spans = column_spans(xs, gap, differences=differences)
            if len(spans) == (8 if kind == 'xp' else 5) and spans not in layouts:
                if all(4 <= b-c <= 9 for (_, c), (b, _) in zip(spans, spans[1:])):
                    layouts.append(spans)
        if len(layouts) != 1:
            return None
        words = []
        for a,b in layouts[0]:
            word=decode_word(mask[:,a:b])
            if word is None:
                return None
            words.append(word)
        line = ' '.join(words)
        match = re.fullmatch(pattern, line)
        if not match:
            return None
        reads.append((line, tuple(map(int, match.groups()))))
    return reads[0][1] if reads[0] == reads[1] else None


def inventory_summary():
    """Aggregate exact corpus coverage, not measured OCR accuracy.

    Report distinct unpadded shapes and labels by profile and threshold.
    A label may be represented at every threshold without having enough
    matching geometry to pass strict paired segmentation. No game text,
    player data or runtime masks are included.
    """
    import string
    expected=set(string.ascii_letters+string.digits+".,:;!?+-/()[]%'\"&@#$=")
    data=inventory()
    profiles={}
    all_labels=set()
    all_shapes={}
    for profile,thresholds in sorted(data.items()):
        summaries={}
        sets=[]
        for threshold,labels in sorted(thresholds.items()):
            shapes={}
            for label,variants in labels.items():
                for h,w,bits in variants:
                    key=(h,w,bits)
                    shapes.setdefault(key,set()).add(label)
                    all_shapes.setdefault(key,set()).add(label)
            observed={label for values in shapes.values() for label in values}
            singles={label for label in observed if len(label)==1}
            all_labels.update(observed)
            sets.append(singles)
            summaries[threshold]=dict(
                distinct_shapes=len(shapes),
                single_labels=len(singles),
                joined_labels=sum(len(label)>1 for label in observed),
                conflicting_shapes=sum(len(values)>1 for values in shapes.values()),
                missing=sorted(expected-singles),
            )
        common=set.intersection(*sets) if sets else set()
        profiles[profile]=dict(thresholds=summaries,
                               common_single_labels=len(common),
                               missing_common=sorted(expected-common))
    singles={label for label in all_labels if len(label)==1}
    return dict(scope='Static verified glyph corpus; label coverage is not recognition accuracy or paired geometry coverage.',
                distinct_shapes=len(all_shapes),
                single_labels=len(singles),
                joined_labels=sum(len(label)>1 for label in all_labels),
                conflicting_shapes=sum(len(values)>1 for values in all_shapes.values()),
                missing=sorted(expected-singles),profiles=profiles)


def normalized_ambiguity_summary():
    """Report decoder-index conflicts after actual baseline normalization.

    A digit or character may share a mask with another label, even when
    the raw source shapes differ in height. Counts are static corpus
    coverage, not paired capture coverage or gameplay recognition accuracy.
    """
    def summarize(index):
        conflicts={}
        unique=set()
        for bucket in index.values():
            for labels in bucket.values():
                if len(labels)==1:
                    unique.update(labels)
                elif len(labels)>1:
                    key=' / '.join(sorted(labels))
                    conflicts[key]=conflicts.get(key,0)+1
        return dict(conflicting_shapes=sum(conflicts.values()),conflict_groups=conflicts,
                    unique_digit_labels=sorted(unique & set('0123456789')),
                    missing_unique_digits=sorted(set('0123456789')-unique))
    from paired_glyphs import THRESHOLDS,profile_index
    return dict(scope='Normalized static decoder indexes; unique labels do not establish capture accuracy or paired coverage.',
                pooled={str(h):summarize(glyph_index(h)) for h in (9,12)},
                paired_profiles={p:{str(h):{str(t):summarize(profile_index(p,t,h))
                    for t in ts} for h in (9,12)} for p,ts in THRESHOLDS.items()})
