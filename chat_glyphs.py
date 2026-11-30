"""Exact, colour-independent candidate glyph decoder (research only).

Native shapes from five colour profiles. Colour isolation is upstream; no
resizing or automatic reward authorization. A nine-row body can be padded
below for a twelve-row line, preserving the baseline.
"""
import base64
import json
import zlib
from functools import lru_cache

import numpy as np

from chat_glyph_data import DATA


@lru_cache(maxsize=1)
def inventory():
    return json.loads(zlib.decompress(base64.b64decode(DATA)))


@lru_cache(maxsize=12)
def glyph_index(height, exclude_profile=None):
    index = {}
    for profile, thresholds in inventory().items():
        if profile == exclude_profile:
            continue
        for labels in thresholds.values():
            for label, variants in labels.items():
                for h, width, bits in variants:
                    if h > height:
                        continue
                    mask = np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8),
                                         count=h*width).reshape(h, width)
                    if h < height:
                        mask = np.pad(mask, ((0, height-h), (0, 0)))
                    key = np.packbits(mask).tobytes()
                    index.setdefault(width, {}).setdefault(key, set()).add(label)
    return index


def decode_word(mask, *, exclude_profile=None):
    """Decode a complete word only when exactly one distinct spelling exists."""
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 2 or mask.shape[0] not in (9, 12) or not 1 <= mask.shape[1] <= 128:
        return None
    ink = mask.any(0)
    end = len(ink)
    if not ink[0] or not ink[-1]:
        return None
    index = glyph_index(mask.shape[0], exclude_profile)

    @lru_cache(maxsize=None)
    def paths(start):
        if start == end:
            return ('',)
        found = []
        for width, shapes in index.items():
            stop = start + width
            if stop > end or not ink[stop-1] or (stop < end and ink[stop]):
                continue
            labels = shapes.get(np.packbits(mask[:, start:stop]).tobytes(), ())
            if not labels:
                continue
            nxt = stop
            while nxt < end and not ink[nxt]:
                nxt += 1
            if stop < end and not 1 <= nxt-stop <= 3:
                continue
            for label in labels:
                for tail in paths(nxt):
                    candidate = label+tail
                    if candidate in found:
                        continue
                    found.append(candidate)
                    if len(found) > 1:
                        return tuple(found)
        return tuple(found)

    result = paths(0)
    return result[0] if len(result) == 1 else None


def decode_word_pair(low, high, *, exclude_profile=None):
    a = decode_word(low, exclude_profile=exclude_profile)
    b = decode_word(high, exclude_profile=exclude_profile)
    return a if a is not None and a == b else None
