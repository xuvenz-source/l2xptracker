"""Conservative local character identity for session organisation.

Name OCR is never a chat recipient or reward authority. Only two agreeing
reads of a tightly calibrated name field, on separate accepted captures,
can attach a name. A confirmed change never relabels an existing session.
"""
import re
import queue
import threading
import numpy as np


def clean_character(value):
    if not isinstance(value,str):return None
    value=value.strip()
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{1,31}',value):return None
    if value.casefold() in {'you','adena','hp','mp','xp','level','unknown','loading','none'}:return None
    return value


def name_region_inside(region,frame):
    if not isinstance(region,dict) or not isinstance(frame,dict):return False
    keys=('left','top','width','height')
    if not all(type(r.get(k)) is int for r in (region,frame) for k in keys):return False
    x,y,w,h=(region[k] for k in keys)
    a,b,c,d=(frame[k] for k in keys)
    return (12<=w<=512 and 7<=h<=32 and a<=x and b<=y
            and x+w<=a+c and y+h<=b+d)


def read_character(rgb):
    """Two exact text votes; no spelling repair or language guessing."""
    import pytesseract
    from PIL import Image,ImageOps
    if rgb.ndim!=3 or rgb.shape[2]!=3 or not 7<=rgb.shape[0]<=32 or not 12<=rgb.shape[1]<=512:return None
    gray=Image.fromarray(rgb).convert('L')
    masks=[]
    for threshold in (160,190):
        mask=gray.point(lambda v:0 if v>=threshold else 255)
        if mask.getextrema()!=(0,255):return None
        # Both geometries must be viable before launching either process.
        ink=np.asarray(mask)==0
        if ink[0].any() or ink[-1].any() or ink[:,0].any() or ink[:,-1].any():return None
        masks.append(mask)
    first=None
    for i,mask in enumerate(masks):
        image=ImageOps.expand(mask.resize((mask.width*4,mask.height*4),Image.Resampling.NEAREST),border=12,fill=255)
        text=pytesseract.image_to_string(image,config='--psm 7',lang='eng',timeout=3)
        vote=clean_character(text)
        if vote is None:return None
        if i==0:first=vote
        elif vote!=first:return None
    return first


class CharacterMonitor:
    """One bounded worker reusing accepted player-frame pixels.

    Called on the GUI thread. Results are tied to the exact session, capture
    context and crop. No raw screenshot, text vote or name enters diagnostics.
    """
    def __init__(self,reader=read_character):
        self.reader=reader;self.results=queue.SimpleQueue();self.busy=False
        self.context=None;self.pending=None;self.next_read=0;self.last_pixels=None
        self.epoch=0

    def invalidate(self):
        """An interrupted capture cannot provide continuity for a name vote.

        Retain worker ownership until its queued result is drained, but
        prevent an in-flight result from crossing the interruption.
        """
        self.epoch+=1
        self.context=None;self.pending=None;self.next_read=0;self.last_pixels=None

    def observe_frame(self,app,config,key,stamp,rgb,now):
        region=config.get('name_region')
        frame=(config.get('vitals') or {}).get('frame')
        session=getattr(app,'session_id',None)
        active=bool(key is not None and session and app.running and name_region_inside(region,frame))
        context=(self.epoch,key,session,tuple(region[k] for k in ('left','top','width','height')),
                 tuple(frame[k] for k in ('left','top','width','height'))) if active else None
        if context!=self.context:
            self.context=context;self.pending=None;self.next_read=0;self.last_pixels=None
        while True:
            try:token,captured,name=self.results.get_nowait()
            except queue.Empty:break
            self.busy=False
            if context is None or token!=context or not 0<=now-captured<=12:
                continue
            name=clean_character(name)
            if name is None:
                self.pending=None;self.last_pixels=None;self.next_read=now+10;continue
            if self.pending is None or self.pending[0]!=name or captured-self.pending[1]>12:
                self.pending=(name,captured);self.next_read=min(self.next_read,now+1);continue
            if captured<=self.pending[1]:continue
            self.pending=None
            current=clean_character(getattr(app,'session_character',None))
            if current is None:
                app.session_character=name
            elif current.casefold()!=name.casefold():
                app.session_character_changed=True
            self.next_read=now+10
        if context is None or self.busy or now<self.next_read or not 0<=now-stamp<=1.5:return
        x=region['left']-frame['left'];y=region['top']-frame['top']
        w=region['width'];h=region['height']
        crop=rgb[y:y+h,x:x+w]
        if crop.shape!=(h,w,3):return
        pixels=crop.tobytes()
        # A verified name is not re-OCR'd on identical pixels. A pending
        # confirmation always needs a new accepted capture, not a cache vote.
        if self.pending is None and clean_character(getattr(app,'session_character',None)) and pixels==self.last_pixels:
            return
        self.last_pixels=pixels;self.next_read=now+3;self.busy=True
        owned=crop.copy()
        def work():
            try:name=self.reader(owned)
            except Exception:name=None
            finally:self.results.put((context,stamp,name))
        try:threading.Thread(target=work,daemon=True).start()
        except Exception:self.busy=False
