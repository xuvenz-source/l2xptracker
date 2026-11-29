"""Offline candidate selection for shadow mode, never authoritative OCR."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import string
from PIL import ImageFont
from calibrate_tahoma import render_character, trim, digit_separation
from chat_native import HEIGHT, THRESHOLDS
from font_library import chat_library, packed_mask


def reference_digits(size, kind, threshold):
    labels = chat_library().get(f'{size}:{kind}:{threshold}', {})
    result = {}
    for digit in string.digits:
        masks = []
        for shape, bits in labels.get('d:'+digit, ()):
            h,w = map(int,shape.split('x'))
            mask = trim(packed_mask(h,w,bits.to_bytes((h*w+7)//8,'big')))
            if mask is not None:
                masks.append(mask)
        if masks:
            result[digit] = masks
    return result


def score(masks, reference):
    """Require every observed digit to match an exact known variant."""
    if len(reference) < 5 or len(masks) != 10 or digit_separation(masks):
        return None
    for digit, variants in reference.items():
        mask = masks[digit]
        if not any(mask.shape == v.shape and (mask == v).all() for v in variants):
            return None
    return len(reference)


def select_profiles(font_dir, sizes=range(8,25), coverage=(80,112,140,175,210,240)):
    """Return only uniquely supported configurations; ties remain unresolved."""
    sizes, coverage = tuple(sizes), tuple(sorted(set(coverage)))
    refs = {(kind,size): [reference_digits(size,kind,t) for t in THRESHOLDS[kind]]
            for kind in ('xp','adena') for size in HEIGHT}
    candidates = {key: [] for key in refs}
    for name in ('tahoma.ttf','tahomabd.ttf'):
        path = Path(font_dir)/name
        if not path.is_file():
            continue
        with path.open('rb') as stream:
            raw=stream.read(16*1024*1024+1)
        if len(raw)>16*1024*1024:continue
        digest = sha256(raw).hexdigest()
        for pixels in sizes:
            font = ImageFont.truetype(BytesIO(raw),pixels)
            rasters = {d:render_character(font,d) for d in string.digits}
            masks = {t:{d:m for d,a in rasters.items() if (m:=trim(a>=t)) is not None} for t in coverage}
            for (kind,size), (low,high) in refs.items():
                first = [t for t in coverage if score(masks[t],low) is not None]
                second = [t for t in coverage if score(masks[t],high) is not None]
                for a in first:
                    for b in second:
                        if a < b:
                            candidates[kind,size].append(dict(kind=kind,size=size,font=name,
                                sha256=digest,pixels=pixels,thresholds=[a,b]))
    return dict(schema=1,profiles=[rows[0] for rows in candidates.values() if len(rows)==1]), {
        f'{kind}:{size}':len(rows) for (kind,size),rows in candidates.items()}


def save_selected_profiles(path, config):
    """Atomically save a nonempty selection without replacing manual profiles."""
    import json
    import os
    import tempfile
    path = Path(path)
    if not config.get('profiles'):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.calibration-', dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(config,stream,indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        # Windows and POSIX hard links fail if the destination already exists.
        os.link(temporary,path)
        return True
    finally:
        os.unlink(temporary)
