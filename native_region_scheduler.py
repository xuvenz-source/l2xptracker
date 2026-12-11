"""Source-independent scheduling for native HUD/status/target consumers.

Single owner; no capture, OCR, threads, UI, history or rewards. Call on every
capture poll even when no consumer is due. The owner must recheck policy and
window context at result commitment, and interrupt on stop/rebind.
"""
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType
import math
import numpy as np
from window_capture import MAX_AGE

VALID_CONTEXTS=frozenset(('focused','background_visible','background_obstructed'))
DEFAULT_GROUPS={'vitals':(('player',),.15),'progress':(('level','percent'),1.),
                'target':(('target',),.25),'character':(('player',),1.)}


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


@dataclass(frozen=True)
class RegionDelivery:
    group:str
    token:int
    epoch:int
    revision:int
    sequence:int
    generation:int
    received_at:float
    contexts:tuple
    crops:object
    baseline:bool
    continuity:int=0


class NativeRegionScheduler:
    def __init__(self,regions,groups=None):
        self.regions={k:dict(v) for k,v in regions.items()}
        groups=({k:v for k,v in DEFAULT_GROUPS.items()
                 if k!='character' and set(v[0]).issubset(regions)} if groups is None else groups)
        self.groups={}
        for name,(members,interval) in groups.items():
            if (not isinstance(name,str) or not name or not members
                    or len(set(members))!=len(members) or not set(members).issubset(regions)
                    or not finite(interval) or not .05<=interval<=10):
                raise ValueError('Invalid native region group')
            self.groups[name]=(tuple(members),interval)
        self.counts={k:Counter() for k in self.groups}
        self.due={};self.keys={};self.current={}
        self.baselines=set(self.groups);self.serial=0
        self.continuities=dict.fromkeys(self.groups,0)
        self.epoch=None;self.revision=None;self.generation=None
        self.sequence=None;self.received=None;self.tick=None;self.last_clock=None

    def _invalidate(self,name):
        if name in self.keys or name in self.current:
            self.counts[name]['interruptions']+=1
        if name in self.keys or name in self.current:
            self.continuities[name]+=1
        self.keys.pop(name,None);self.current.pop(name,None)
        self.baselines.add(name)

    def reject(self,name):
        """An unreadable observation must not confirm an earlier vote."""
        self._invalidate(name);self.counts[name]['recognition_rejected']+=1

    def defer(self,name):
        """A deliberately unprocessed delivery breaks local continuity."""
        self._invalidate(name);self.counts[name]['deferred']+=1

    def interrupt(self):
        for name in self.groups:self._invalidate(name)
        self.sequence=None;self.received=None;self.tick=None;self.generation=None

    def _contexts(self,members,contexts):
        values=tuple(contexts.get(r) for r in members)
        if any(v not in VALID_CONTEXTS for v in values):return None
        return values

    def advance(self,poll,revision,contexts,now,*,eligible=True):
        """Return due deliveries from one already-read native batch.

        Preserve cadence across interruptions. Withheld optional regions affect
        only dependent consumers. No pixel retention after the returned result.
        """
        if not finite(now) or (self.last_clock is not None and now<self.last_clock):
            self.interrupt()
            return {}
        self.last_clock=now
        if not eligible or type(revision) is not int or revision<0:
            self.interrupt();return {}
        if (poll.epoch,revision)!=(self.epoch,self.revision):
            self.interrupt();self.epoch=poll.epoch;self.revision=revision
        if poll.status not in ('frame','no_new_frame'):
            self.interrupt();return {}
        for name,(members,_) in self.groups.items():
            observed=self._contexts(members,contexts)
            key=self.keys.get(name)
            if observed is None or (key is not None and key[0]!=observed):
                self._invalidate(name)
        if poll.status=='no_new_frame':
            if self.received is None or not 0<=now-self.received<=MAX_AGE:
                self.interrupt()
            return {}
        b=poll.batch
        try:
            if (b is None or any(type(v) is not int or v<0 for v in
                    (b.sequence,b.generation,b.source_tick)) or b.sequence==0
                    or not finite(b.received_at) or not 0<=now-b.received_at<=MAX_AGE
                    or b.unavailable.intersection(b.crops)
                    or not set(self.regions).issubset(set(b.crops)|b.unavailable)):
                raise ValueError('Invalid batch')
            if self.sequence is not None:
                if (b.sequence<self.sequence or b.generation<self.generation
                        or b.source_tick<self.tick or b.received_at<self.received):
                    raise ValueError('Regressed batch')
                if b.sequence==self.sequence:
                    if (b.generation,b.source_tick,b.received_at)!=(self.generation,self.tick,self.received):
                        raise ValueError('Conflicting duplicate')
                    return {}
                if b.source_tick==self.tick:raise ValueError('Duplicate source tick')
                if b.generation!=self.generation or b.received_at-self.received>MAX_AGE:
                    self.interrupt()
            self.sequence,self.generation,self.received,self.tick=(
                b.sequence,b.generation,b.received_at,b.source_tick)
        except (AttributeError,TypeError,ValueError):
            self.interrupt();return {}
        out={}
        for name,(members,interval) in self.groups.items():
            observed=self._contexts(members,contexts)
            try:
                if observed is None or b.unavailable.intersection(members):
                    raise ValueError('Unavailable region')
                epochs=tuple(b.region_epochs.get(r,0) for r in members)
                if any(type(v) is not int or v<0 for v in epochs):
                    raise ValueError('Invalid local epoch')
                crops={r:b.crops[r] for r in members}
                for r,rgb in crops.items():
                    rect=self.regions[r]
                    if (not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8
                            or rgb.shape!=(rect['height'],rect['width'],3)
                            or rgb.flags.writeable):
                        raise ValueError('Invalid crop')
            except (AttributeError,KeyError,TypeError,ValueError):
                self._invalidate(name);self.counts[name]['unavailable']+=1;continue
            key=(observed,epochs)
            if self.keys.get(name)!=key:
                self._invalidate(name);self.keys[name]=key
            if now<self.due.get(name,-math.inf):
                self.counts[name]['not_due']+=1;continue
            self.due[name]=now+interval
            self.serial+=1;token=self.serial
            self.current[name]=token
            baseline=name in self.baselines
            self.baselines.discard(name)
            self.counts[name]['delivered']+=1
            if baseline:self.counts[name]['baselines']+=1
            out[name]=RegionDelivery(name,token,self.epoch,revision,b.sequence,b.generation,
                b.received_at,observed,MappingProxyType(crops),baseline,self.continuities[name])
        return out

    def accepts(self,delivery,now,revision,contexts,*,eligible=True):
        """Recheck at result commit; never promotes a candidate to a reward."""
        name=delivery.group
        if not eligible or not finite(now) or name not in self.groups:return False
        members,_=self.groups[name]
        return (self.current.get(name)==delivery.token and self.epoch==delivery.epoch
                and self.revision==revision==delivery.revision
                and self.generation==delivery.generation
                and 0<=now-delivery.received_at<=MAX_AGE
                and self._contexts(members,contexts)==delivery.contexts)

    def report(self):
        return {k:dict(v) for k,v in self.counts.items()}
