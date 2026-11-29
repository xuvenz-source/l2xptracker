"""Offline experimental factory; no automatic promotion into live OCR."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import string

from PIL import ImageFont
from calibrate_tahoma import render_character, trim, digit_separation
from experimental_digits import ExperimentalDigits


@lru_cache(maxsize=16)
def _build(font_bytes, pixels, thresholds):
    font = ImageFont.truetype(BytesIO(font_bytes), pixels)
    rasters = {digit: render_character(font, digit) for digit in string.digits}
    readers = []
    for threshold in thresholds:
        masks = {digit: trim(raster >= threshold)
                 for digit, raster in rasters.items()}
        if any(mask is None for mask in masks.values()):
            raise ValueError("Missing numerical glyph")
        if digit_separation(masks):
            raise ValueError("Numerical glyphs differ by at most one pixel")
        readers.append(ExperimentalDigits(masks))
    return tuple(readers)


def load_readers(font_path, expected_sha256, pixels, thresholds):
    """Load two exact readers from explicitly selected, fingerprinted font bytes.

    Raises on invalid inputs. Caller must retain existing OCR on failure.
    Cache is bounded and keyed by actual font bytes and rendering parameters.
    """
    thresholds = tuple(thresholds)
    if type(pixels) is not int or not 6 <= pixels <= 40:
        raise ValueError("Font size must be 6–40 pixels")
    if (len(thresholds) != 2 or any(type(t) is not int or not 1 <= t <= 255
                                    for t in thresholds)
            or thresholds[0] >= thresholds[1]):
        raise ValueError("Two increasing coverage thresholds are required")
    path = Path(font_path)
    if path.name.lower() not in ("tahoma.ttf", "tahomabd.ttf"):
        raise ValueError("Expected locally installed Tahoma")
    with path.open("rb") as stream:
        font_bytes = stream.read(16 * 1024 * 1024 + 1)
    if len(font_bytes) > 16 * 1024 * 1024:
        raise ValueError("Font exceeds size limit")
    if sha256(font_bytes).hexdigest() != expected_sha256:
        raise ValueError("Font fingerprint differs from calibration")
    return _build(font_bytes, pixels, thresholds)


def clear_cache():
    _build.cache_clear()
