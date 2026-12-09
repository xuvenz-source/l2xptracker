"""Target-frame foundation, deliberately not connected to live capture yet.

Only calibrated, revision-accepted name crops may reach the reader. Target
names identify selected targets, not verified kills. Unknown observations
break continuity. Persist confirmed intervals, never extrapolate into gaps.
"""
import re
from datetime import datetime
import numpy as np

SCHEMA=1
MAX_SPANS=50000
MAX_GAP_SECONDS=2.5

def clean_target(value):
    if not isinstance(value,str):return None
    lines=[line.strip() for line in value.splitlines() if line.strip()]
    if len(lines)!=1:return None
    value=' '.join(lines[0].split())
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '’-]{0,63}",value):return None
    if value.casefold() in {'unknown','none','no target','target','loading','you','hp','mp','adena','xp'}:return None
    return value

def stamp(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?',value):
        raise ValueError('Invalid target capture timestamp')
    return datetime.fromisoformat(value)

def canonical(value):
    return stamp(value).isoformat(timespec='microseconds')

def _name_view(rgb,region):
    """Validated frame-local view; only private synchronous consumers use it."""
    image=np.asarray(rgb)
    if image.dtype!=np.uint8 or image.ndim!=3 or image.shape[2]!=3 or not isinstance(region,dict):return None
    x,y,w,h=(region.get(k) for k in ('left','top','width','height'))
    if any(type(v) is not int for v in (x,y,w,h)):return None
    if min(x,y)<0 or not 12<=w<=512 or not 7<=h<=32 or x+w>image.shape[1] or y+h>image.shape[0]:return None
    return image[y:y+h,x:x+w]

def name_crop(rgb,region):
    """Return owned name pixels, relative to the captured frame."""
    view=_name_view(rgb,region)
    return None if view is None else view.copy()

def target_name_mask_details(rgb):
    """Existing provisional geometry gate with a fixed diagnostic reason.

    These reasons describe a calibrated crop, never target presence.
    The first failing threshold retains its original rejection order.
    """
    from PIL import Image
    if (not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8 or rgb.ndim!=3
            or rgb.shape[2]!=3 or not 7<=rgb.shape[0]<=32 or not 12<=rgb.shape[1]<=512):
        return None,'geometry'
    gray=np.asarray(Image.fromarray(rgb).convert('L'))
    masks=[]
    for threshold in (160,190):
        ink=gray>=threshold
        if not ink.any():return None,'empty'
        if ink.all():return None,'full'
        if ink[0].any() or ink[-1].any() or ink[:,0].any() or ink[:,-1].any():
            return None,'edge_pixels'
        masks.append(ink)
    return tuple(masks),'geometry_verified'


def target_name_masks(rgb):
    """Shared provisional native threshold masks; reject clipped or empty ink."""
    return target_name_mask_details(rgb)[0]

def read_target_name(rgb,ocr=None):
    """Two exact threshold votes; no repair, dictionary guesses or absence claim.

    Provisional OCR profile requiring prospective live calibration.
    """
    from PIL import Image,ImageOps
    masks=target_name_masks(rgb)
    if masks is None:return None
    if ocr is None:
        import pytesseract
        ocr=pytesseract.image_to_string
    votes=[]
    for ink in masks:
        mask=Image.fromarray(np.where(ink,0,255).astype(np.uint8))
        image=ImageOps.expand(mask.resize((mask.width*4,mask.height*4),Image.Resampling.NEAREST),border=12,fill=255)
        vote=clean_target(ocr(image,config='--psm 7',lang='eng',timeout=3))
        if vote is None:return None
        votes.append(vote)
    return votes[0] if votes[0]==votes[1] else None

def validate_spans(value):
    """Strict optional JSON field. Reject the entire invalid timeline."""
    if not isinstance(value,list) or len(value)>MAX_SPANS:raise ValueError('Invalid target timeline')
    result=[];previous=None
    for row in value:
        if not isinstance(row,dict) or set(row)!={'start','end','name'}:raise ValueError('Invalid target interval')
        start,end=canonical(row['start']),canonical(row['end'])
        name=clean_target(row['name'])
        if name is None or start>end or (previous is not None and start<=previous):
            raise ValueError('Invalid or overlapping target intervals')
        result.append(dict(start=start,end=end,name=name));previous=end
    return result

class TargetTimeline:
    """GUI-owned recorder; one observation per distinct accepted capture.

    Revision keys must include session, target window identity and policy.
    A rejected/unreadable capture, changed key, or gap breaks continuity.
    Confirmation starts at the second observation, never retrospectively.
    The most recent stable interval ends at its last confirmed observation.
    """
    def __init__(self):
        self.spans=[];self.key=None;self.pending=None;self.last=None;self.active=False
        self.saturated=False

    def interrupt(self):
        self.key=None;self.pending=None;self.active=False

    def observe(self,key,captured,name):
        t=canonical(captured)
        if self.last is not None and t<=self.last:
            self.interrupt()
            return False
        gap=self.last is not None and (stamp(t)-stamp(self.last)).total_seconds()>MAX_GAP_SECONDS
        if key is None or key!=self.key or gap:self.interrupt()
        self.last=t;self.key=key
        name=clean_target(name)
        if key is None or name is None or self.saturated:
            self.interrupt();return False
        if self.pending!=name:
            self.pending=name;self.active=False;return False
        if self.active:
            self.spans[-1]['end']=t
            return True
        if len(self.spans)>=MAX_SPANS:
            self.saturated=True;self.interrupt();return False
        self.spans.append(dict(start=t,end=t,name=name))
        self.active=True
        return True

    def snapshot(self):
        return [dict(row) for row in self.spans]

    def archive_data(self):
        return dict(schema=SCHEMA,spans=self.snapshot(),saturated=self.saturated)


def validate_tracking(value):
    """Missing field is a legacy session, never a fabricated empty capture."""
    if value is None:return None
    if (not isinstance(value,dict) or set(value)!={'schema','spans','saturated'}
            or type(value['schema']) is not int or value['schema']!=SCHEMA
            or type(value['saturated']) is not bool):
        raise ValueError('Unsupported target tracking data')
    return dict(schema=SCHEMA,spans=validate_spans(value['spans']),saturated=value['saturated'])
