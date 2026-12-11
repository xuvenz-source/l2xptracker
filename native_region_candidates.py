"""Single-owner native region recognition adapter; candidates only.

No capture reads, OCR subprocesses, Tk updates, event interpretation or
archive writes. The owner supplies a current policy/context snapshot and
calls advance on every capture poll, including gaps and no-frame polls.
"""
from collections import Counter
from dataclasses import dataclass, replace
from decimal import Decimal
import math
import time
from PIL import Image
from leveling import binding_for
from status_digits import recognise_status
from vitals import clean_vitals, crop_bar, bar_fraction
from target_calibration import validate_calibration, matches_binding
from target_frame_candidate import frame_candidate
from target_tracking import clean_target
from native_region_scheduler import NativeRegionScheduler, DEFAULT_GROUPS


@dataclass(frozen=True)
class RegionCandidate:
    delivery:object  # metadata only; crops are stripped before storage
    values:tuple


def _fraction(value):
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
        return None
    return float(value)


def _normalise(group,values):
    if not isinstance(values,tuple) or len(values)!=2:return None
    a,b=values
    if group=='vitals':
        a,b=_fraction(a),_fraction(b)
        return (a,b) if a is not None or b is not None else None
    if group=='progress':
        if (type(a) is not int or not 1<=a<=999 or not isinstance(b,Decimal)
                or not b.is_finite() or not Decimal(0)<=b<=Decimal(100)):
            return None
        return (a,b)
    if group=='target':
        if a!='target':return None
        name=clean_target(b)
        return ('target',name) if b is None or name is not None else None
    return None


def candidate_readers(target,regions,status,saved):
    """Build native-only readers from the exact existing calibration."""
    readers={}
    if isinstance(status,dict) and status.get('binding')==binding_for(target):
        configured=status.get('regions',{})
        if all(k in regions and regions[k]==configured.get(k) for k in ('level','percent')):
            def read_progress(crops):
                return tuple(recognise_status(Image.fromarray(crops[k]),k)
                             for k in ('level','percent'))
            readers['progress']=read_progress
        v=clean_vitals(status.get('vitals'),target.width,target.height)
        if v is not None and regions.get('player')==v['frame']:
            bars=v['bars']
            def read_vitals(crops):
                return tuple(bar_fraction(crop_bar(crops['player'],bars[k]),k)
                             for k in ('hp','mp'))
            readers['vitals']=read_vitals
    if 'target' in regions:
        try:
            c=validate_calibration((saved or {}).get('target_calibration'))
            binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
            if c['enabled'] and matches_binding(c,binding) and c['frame']==regions['target']:
                name=dict(c['name'])
                def read_target(crops):
                    result=frame_candidate(crops['target'],name)
                    return result['presence'],result['name']
                readers['target']=read_target
        except (ValueError,TypeError,AttributeError,KeyError):
            pass
    return readers


class NativeRegionCandidates:
    def __init__(self,regions,readers,*,clock=time.monotonic):
        if not set(readers).issubset(DEFAULT_GROUPS):
            raise ValueError('Unknown native candidate group')
        self.scheduler=NativeRegionScheduler(regions,{k:DEFAULT_GROUPS[k] for k in readers})
        self.readers=dict(readers);self.clock=clock
        self.current={};self.counts={k:Counter() for k in readers}

    def interrupt(self):
        self.scheduler.interrupt();self.current.clear()

    def _accepted(self,delivery,policy):
        try:
            revision,contexts,eligible=policy()
            return self.scheduler.accepts(delivery,self.clock(),revision,contexts,eligible=eligible)
        except Exception:return False

    def snapshot(self,policy):
        """Return only current scalar candidates; invalidation is permanent."""
        for group,candidate in tuple(self.current.items()):
            if not self._accepted(candidate.delivery,policy):
                self.current.pop(group,None)
                self.counts[group]['invalidated']+=1
        return dict(self.current)

    def advance(self,poll,revision,contexts,policy,*,eligible=True):
        deliveries=self.scheduler.advance(poll,revision,contexts,self.clock(),eligible=eligible)
        self.snapshot(policy)
        for group,delivery in deliveries.items():
            self.current.pop(group,None)
            count=self.counts[group]
            if not self._accepted(delivery,policy):
                count['discarded']+=1;continue
            count['attempts']+=1
            try:values=_normalise(group,self.readers[group](delivery.crops))
            except Exception:
                count['errors']+=1;continue
            if not self._accepted(delivery,policy):
                count['discarded']+=1;continue
            if values is None:
                count['abstained']+=1;continue
            self.current[group]=RegionCandidate(replace(delivery,crops=None),values)
            count['candidates']+=1
        return self.snapshot(policy)

    def report(self):
        return dict(counts={k:dict(v) for k,v in self.counts.items()},
                    scheduling=self.scheduler.report(),
                    scope='Native scalar candidates only; no verified readings or attribution.')
