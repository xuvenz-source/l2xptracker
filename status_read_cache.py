"""Short-lived, exact player-status witnesses; no approximate OCR caching."""
from dataclasses import dataclass

STATUS_CACHE_SECONDS=10.0
STATUS_CACHE_MAX_BYTES=64*1024

@dataclass(frozen=True)
class StatusWitness:
    context: tuple
    pixels: tuple
    values: tuple
    captured_at: float

def status_context(generation,run_id,target,regions,revision,focus_only,cap):
    return (generation,run_id,target.hwnd,target.pid,revision,focus_only,cap,
            tuple((k,tuple(sorted(r.items()))) for k,r in sorted(regions.items())))

def exact_pixels(images):
    """Bound retained raw pixels; include geometry and mode in identity."""
    crops=(images['level'],images['percent'])
    # Preflight both inputs before serializing either. Oversized pairs and
    # non-RGB captures must still use the original reader, but cannot cache.
    if any(im.mode!='RGB' for im in crops):return None
    if sum(im.width*im.height*3 for im in crops)>STATUS_CACHE_MAX_BYTES:return None
    fields=[];size=0
    for image in crops:
        raw=image.tobytes()
        size+=len(raw)
        if size>STATUS_CACHE_MAX_BYTES:return None
        fields.append((image.mode,image.size,raw))
    return tuple(fields)

def read_status_pair(images,context,prior,confirmed,now,reader):
    """Return values, fresh witness (if any), and cache-hit flag.

    Only a previously accepted complete reading may be reused, only for
    identical pixels and context, and never while confirmation is pending.
    A hit never extends the witness lifetime.
    """
    pixels=exact_pixels(images)
    if (pixels is not None and prior is not None and confirmed is not None
            and prior.context==context and prior.pixels==pixels
            and prior.values==confirmed and 0<=now-prior.captured_at<STATUS_CACHE_SECONDS):
        return prior.values[0],prior.values[1],prior,True
    level=reader(images['level'],'level')
    percent=reader(images['percent'],'percent')
    witness=StatusWitness(context,pixels,(level,percent),now) if pixels is not None and level is not None and percent is not None else None
    return level,percent,witness,False
