"""Bounded native-only calibrated region recognition preview.

Consumes crops from the existing trial source; never starts capture, OCR,
updates HUD/target history, or exports actual readings or pixels.
"""
from collections import Counter
import math
import time
import numpy as np
from PIL import Image
from leveling import binding_for
from vitals import clean_vitals, crop_bar, bar_fraction
from target_calibration import validate_calibration, matches_binding
from status_digits import recognise_status
from target_frame_candidate import frame_candidate
from window_capture import MAX_AGE

CONTEXTS=frozenset(('focused','background_visible','background_obstructed'))
INTERVAL=1.
LIMIT=16
OUTCOMES=frozenset(('candidate','abstained','presence_candidate','name_candidate'))


def readers_for(target,regions,status,saved):
    """Use copied, matching calibration only; never infer missing regions."""
    readers={}
    if isinstance(status,dict) and status.get('binding')==binding_for(target):
        for kind in ('level','percent'):
            if kind in regions and regions[kind]==status.get('regions',{}).get(kind):
                def read(rgb,kind=kind):
                    value=recognise_status(Image.fromarray(rgb),kind)
                    return 'candidate' if value is not None else 'abstained'
                readers[kind]=read
        v=clean_vitals(status.get('vitals'),target.width,target.height)
        if v is not None and regions.get('player')==v['frame']:
            bars=v['bars']
            def read_player(rgb):
                values=[bar_fraction(crop_bar(rgb,rect),kind) for kind,rect in bars.items()]
                return 'candidate' if all(x is not None for x in values) else 'abstained'
            readers['player']=read_player
    if 'target' in regions:
        try:
            c=validate_calibration((saved or {}).get('target_calibration'))
            binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
            if c['enabled'] and matches_binding(c,binding) and c['frame']==regions['target']:
                name=dict(c['name'])
                def read_target(rgb):
                    result=frame_candidate(rgb,name)
                    if result['presence']!='target':return 'abstained'
                    return 'name_candidate' if result['name'] is not None else 'presence_candidate'
                readers['target']=read_target
        except (ValueError,TypeError,AttributeError,KeyError):
            pass
    return readers


class NativeRegionPreview:
    def __init__(self,regions,readers,*,clock=time.monotonic,limit=LIMIT):
        if type(limit) is not int or not 0<=limit<=LIMIT:
            raise ValueError('Invalid preview budget')
        if not set(readers).issubset({'player','level','percent','target'}) or not set(readers).issubset(regions):
            raise ValueError('Invalid preview regions')
        self.regions={k:dict(regions[k]) for k in readers}
        self.readers=dict(readers);self.clock=clock;self.limit=limit
        self.counts={k:Counter() for k in readers};self.due={};self.last={}

    def observe(self,name,batch,context,recheck):
        if name not in self.readers:return
        count=self.counts[name];now=self.clock()
        if context not in CONTEXTS or name in batch.unavailable:
            count['unavailable']+=1;return
        if count['attempts']>=self.limit or now<self.due.get(name,-math.inf):
            return
        key=(batch.generation,batch.sequence)
        if key==self.last.get(name):return
        self.last[name]=key
        self.due[name]=now+INTERVAL
        r=self.regions[name];rgb=batch.crops.get(name)
        if (not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8
                or rgb.shape!=(r['height'],r['width'],3)
                or not 0<=now-batch.received_at<=MAX_AGE):
            count['rejected']+=1;return
        count['attempts']+=1
        try:
            outcome=self.readers[name](rgb)
            if outcome not in OUTCOMES:raise ValueError('Unexpected outcome')
            if recheck()!=context or not 0<=self.clock()-batch.received_at<=MAX_AGE:
                count['discarded']+=1;return
            count[context+'_'+outcome]+=1
        except Exception:
            count['errors']+=1

    def reset_source(self):
        # Preserve the overall budget and cadence across native source epochs.
        self.last.clear()

    def report(self):
        return dict(counts={k:dict(v) for k,v in self.counts.items()},
                    limit_per_region=self.limit,interval_seconds=INTERVAL,
                    scope='Native candidates only; no verified values, target attribution or rewards.')
