"""Bounded numeric-level diagnostic masks and exact negative decode reuse.

No names, raw screenshots, recognition authority or persistence outside the
existing opt-in report. Owners call observe only after candidate policy
validation. A repeated miss never supplies a positive vote.
"""
from collections import OrderedDict,Counter
import numpy as np
from PIL import Image
from font_library import TEMPLATES

MAX_PIXELS=8192
MAX_SAMPLES=4
MISS_REUSES=7


def _valid(rgb):
    return (isinstance(rgb,np.ndarray) and rgb.dtype==np.uint8 and rgb.ndim==3
            and rgb.shape[2]==3 and 0<rgb.shape[0]*rgb.shape[1]<=MAX_PIXELS)


class ExactMissCache:
    """One exact numeric crop, retry decoder after at most seven reuses."""
    def __init__(self):self.clear()
    def clear(self):self.key=None;self.remaining=0
    def reuse(self,rgb):
        if not _valid(rgb) or self.remaining<=0:return False
        if self.key!=(rgb.shape,rgb.tobytes()):return False
        self.remaining-=1
        return True
    def remember(self,rgb,value):
        self.clear()
        if value is None and _valid(rgb):
            self.key=(rgb.shape,rgb.tobytes());self.remaining=MISS_REUSES


class LevelMissEvidence:
    """At most four distinct native-resolution dual-threshold masks."""
    def __init__(self):self.samples=OrderedDict();self.counts=Counter()
    def observe(self,rgb):
        try:
            if not _valid(rgb):
                self.counts['unsupported_crop']+=1;return
            gray=np.asarray(Image.fromarray(rgb).convert('L'))
            thresholds=tuple(TEMPLATES['level'])
            masks=tuple(np.packbits(gray>=t).tobytes().hex() for t in thresholds)
            key=(gray.shape,masks)
            self.counts['observations']+=1
            if key in self.samples:
                self.samples[key]+=1;self.samples.move_to_end(key)
            else:
                self.samples[key]=1
                if len(self.samples)>MAX_SAMPLES:self.samples.popitem(last=False)
        except Exception:self.counts['errors']+=1
    def report(self):
        return dict(scope='Unreadable calibrated numeric level badge only; masks not verified digits.',
                    schema=1,encoding='row-major MSB-first packed bits, zero-padded final byte, hex',
                    thresholds=list(TEMPLATES['level']),max_samples=MAX_SAMPLES,max_pixels=MAX_PIXELS,
                    counts=dict(self.counts),samples=[
                        dict(height=h,width=w,masks=list(masks),observations=count)
                        for ((h,w),masks),count in self.samples.items()])
