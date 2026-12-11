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
from native_status_evidence import LevelMissEvidence,ExactMissCache
from PIL import Image
from leveling import binding_for
from status_digits import recognise_status
from vitals import clean_vitals, crop_bar, bar_fraction, compatible_pair
from vital_digits import recognise_vital_pair
from vital_monitor import numeric_crop
from target_calibration import validate_calibration, matches_binding
from target_frame_candidate import native_frame_candidate as frame_candidate, reviewed_native_geometry
from target_bar_witness import inspect_track
from native_target_track import checked_columns
from target_tracking import clean_target
from character_identity import clean_character
from native_character import character_reader
from native_region_scheduler import NativeRegionScheduler, DEFAULT_GROUPS
from performance_stats import performance

VITAL_CACHE_MAX_BYTES=128*1024


@dataclass(frozen=True)
class RegionCandidate:
    delivery:object  # metadata only; crops are stripped before storage
    values:tuple
    pairs:tuple=(None,None)  # HP/MP only; same-frame independently checked digits
    target_columns:object=None  # fully witnessed rendered track, not HP


def _fraction(value):
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:
        return None
    return float(value)


def checked_pair(pair,fraction):
    if (fraction is None or not isinstance(pair,tuple) or len(pair)!=2
            or any(type(v) is not int for v in pair)
            or not 0<=pair[0]<=pair[1] or not 1<=pair[1]<=999999999):
        return None
    return pair if compatible_pair(pair,fraction) else None


def normalise_vitals(values):
    """Accept independently verified pairs, retaining fill-only abstentions."""
    if not isinstance(values,tuple) or len(values)!=2:return None,(None,None)
    fractions=[];pairs=[]
    for value in values:
        fraction,pair=value if isinstance(value,tuple) and len(value)==2 else (value,None)
        fraction=_fraction(fraction)
        fractions.append(fraction);pairs.append(checked_pair(pair,fraction))
    return (tuple(fractions) if any(v is not None for v in fractions) else None),tuple(pairs)


def _normalise(group,values):
    if group=='character':
        name=clean_character(values)
        return (name,) if name is not None else None
    if not isinstance(values,tuple) or len(values)!=2:return None
    a,b=values
    if group=='vitals':
        return normalise_vitals(values)[0]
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


def target_track_columns(rgb,region):
    try:
        mapped=reviewed_native_geometry(rgb,region)
        if mapped is None:return None
        result=inspect_track(*mapped)
        n=checked_columns(result['columns'])
        if n is not None and result['status']==('empty_track' if n==0 else 'filled_track'):
            return n
    except Exception:pass
    return None


def candidate_readers(target,regions,status,saved,*,level_evidence=False):
    """Build native-only readers from the exact existing calibration."""
    readers={}
    if isinstance(status,dict) and status.get('binding')==binding_for(target):
        configured=status.get('regions',{})
        if all(k in regions and regions[k]==configured.get(k) for k in ('level','percent')):
            progress_counts=Counter();level_misses=LevelMissEvidence() if level_evidence else None
            miss_cache=ExactMissCache()
            def read_progress(crops):
                values=[]
                for k in ('level','percent'):
                    try:
                        if k=='level' and miss_cache.reuse(crops[k]):
                            value=None;progress_counts['level_exact_miss_reused']+=1
                        else:
                            value=recognise_status(Image.fromarray(crops[k]),k)
                            if k=='level':miss_cache.remember(crops[k],value)
                    except Exception:
                        if k=='level':miss_cache.clear()
                        progress_counts[k+'_error']+=1;value=None
                    else:progress_counts[k+('_candidate' if value is not None else '_abstained')]+=1
                    values.append(value)
                return tuple(values)
            read_progress.diagnostic_counts=progress_counts
            read_progress.level_misses=level_misses
            readers['progress']=read_progress
        v=clean_vitals(status.get('vitals'),target.width,target.height)
        if v is not None and regions.get('player')==v['frame']:
            bars=v['bars']
            def read_vitals(crops):
                rgb=crops['player'];result=[]
                for k in ('hp','mp'):
                    fraction=None;pair=None
                    try:
                        fraction=bar_fraction(crop_bar(rgb,bars[k]),k)
                        if fraction is not None:
                            pair=recognise_vital_pair(numeric_crop(rgb,bars[k]),fraction)
                    except Exception:
                        # Numeric failure must not discard an available fill
                        # or suppress the other independently decoded bar.
                        pass
                    result.append((fraction,pair))
                return tuple(result)
            readers['vitals']=read_vitals
            character=character_reader(v['frame'],status.get('name_region'))
            if character is not None:readers['character']=character
    if 'target' in regions:
        try:
            c=validate_calibration((saved or {}).get('target_calibration'))
            binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
            if c['enabled'] and matches_binding(c,binding) and c['frame']==regions['target']:
                name=dict(c['name'])
                target_counts=Counter()
                def read_target(crops):
                    result=frame_candidate(crops['target'],name)
                    reason=result.get('presence_reason')
                    target_counts[reason if reason in ('unsupported_geometry','icon_mismatch','icon_witness') else 'other_presence']+=1
                    if reviewed_native_geometry(crops['target'],name) is not None:
                        target_counts['reviewed_expanded_geometry' if crops['target'].shape==(46,173,3) else 'reviewed_original_geometry']+=1
                    if result['presence']=='target':
                        target_counts['name_candidate' if result['name'] is not None else 'name_abstained']+=1
                    columns=target_track_columns(crops['target'],name) if result['name'] is not None and result['presence']=='target' else None
                    return result['presence'],result['name'],columns
                read_target.diagnostic_counts=target_counts
                readers['target']=read_target
        except (ValueError,TypeError,AttributeError,KeyError):
            pass
    return readers


class NativeRegionCandidates:
    def __init__(self,regions,readers,*,clock=time.monotonic,cache_vitals=False):
        if not set(readers).issubset(DEFAULT_GROUPS):
            raise ValueError('Unknown native candidate group')
        self.scheduler=NativeRegionScheduler(regions,{k:DEFAULT_GROUPS[k] for k in readers})
        self.readers=dict(readers);self.clock=clock
        self.current={};self.counts={k:Counter() for k in readers}
        self.policy_counts=Counter();self.deferred_order=[]
        self.cache_vitals=cache_vitals is True;self.vital_cache=None

    def interrupt(self):
        self.scheduler.interrupt();self.current.clear();self.vital_cache=None

    def _policy(self,policy):
        self.policy_counts['queries']+=1
        try:
            revision,contexts,eligible=policy()
            return revision,dict(contexts),eligible
        except Exception:
            self.policy_counts['errors']+=1
            return None

    def _accepted(self,delivery,state):
        if state is None:return False
        try:
            revision,contexts,eligible=state
            return self.scheduler.accepts(delivery,self.clock(),revision,contexts,eligible=eligible)
        except Exception:return False

    @staticmethod
    def _vital_identity(delivery):
        rgb=delivery.crops['player']
        if rgb.nbytes>VITAL_CACHE_MAX_BYTES:return None
        # Exact bytes, not a hash or similarity threshold. No array retained.
        return (delivery.epoch,delivery.revision,delivery.generation,delivery.continuity,
                delivery.contexts,rgb.shape,rgb.tobytes())

    def snapshot(self,policy,*,replaced=()):
        """Return only current scalar candidates; invalidation is permanent."""
        if not self.current:return {}
        # One fresh, detached context snapshot for all existing scalar
        # candidates. Age is still checked separately for each delivery.
        state=self._policy(policy)
        self.policy_counts['snapshot_candidates']+=len(self.current)
        for group,candidate in tuple(self.current.items()):
            if not self._accepted(candidate.delivery,state):
                self.current.pop(group,None)
                if group=='vitals' and group not in replaced:self.vital_cache=None
                self.counts[group]['invalidated']+=1
        return dict(self.current)

    def _defer(self,group):
        self.scheduler.defer(group)
        if group=='vitals':self.vital_cache=None
        self.counts[group]['deferred_for_chat']+=1
        if group not in self.deferred_order:self.deferred_order.append(group)

    def advance(self,poll,revision,contexts,policy,*,eligible=True,should_yield=None):
        deliveries=self.scheduler.advance(poll,revision,contexts,self.clock(),eligible=eligible)
        if self.vital_cache is not None and 'vitals' not in self.scheduler.current:
            self.vital_cache=None
        if not deliveries:return self.snapshot(policy)
        self.snapshot(policy,replaced=deliveries)
        # A previously deferred due reader gets first opportunity on a
        # later fresh poll. Keep only group names, never old deliveries.
        order=[g for g in self.deferred_order if g in deliveries]
        order.extend(g for g in deliveries if g not in order)
        for group in order:
            delivery=deliveries[group]
            self.current.pop(group,None)
            count=self.counts[group]
            if should_yield is not None and should_yield() is not None:
                self._defer(group);continue
            if not self._accepted(delivery,self._policy(policy)):
                if group=='vitals':self.vital_cache=None
                count['discarded']+=1;continue
            # Context validation itself can consume the remaining budget.
            if should_yield is not None and should_yield() is not None:
                self._defer(group);continue
            if group in self.deferred_order:
                self.deferred_order.remove(group)
                count['deferred_priority_attempts']+=1
            count['attempts']+=1
            pairs=(None,None);columns=None;identity=None;raw=None
            try:
                with performance.timed('native_region_'+group):
                    if group=='vitals' and self.cache_vitals:
                        identity=self._vital_identity(delivery)
                    if (identity is not None and not delivery.baseline
                            and self.vital_cache is not None and self.vital_cache[0]==identity):
                        values,pairs=self.vital_cache[1:]
                        count['exact_input_reused']+=1
                    else:
                        if group=='vitals':self.vital_cache=None
                        count['decoder_calls']+=1
                        raw=self.readers[group](delivery.crops)
                        if group=='vitals':values,pairs=normalise_vitals(raw)
                        elif group=='target' and isinstance(raw,tuple) and len(raw)==3:
                            values=_normalise(group,raw[:2]);columns=checked_columns(raw[2])
                            if values is None or values[1] is None:columns=None
                        else:values=_normalise(group,raw)
            except Exception:
                if group=='vitals':self.vital_cache=None
                count['errors']+=1;continue
            if not self._accepted(delivery,self._policy(policy)):
                if group=='vitals':self.vital_cache=None
                count['discarded']+=1;continue
            if group=='progress' and isinstance(raw,tuple) and len(raw)==2 and raw[0] is None:
                misses=getattr(self.readers[group],'level_misses',None)
                if isinstance(misses,LevelMissEvidence):
                    misses.observe(delivery.crops['level'])
            if values is None:
                count['abstained']+=1
                if group=='progress':self.scheduler.reject(group)
                continue
            self.current[group]=RegionCandidate(replace(delivery,crops=None),values,pairs,columns)
            count['candidates']+=1
            if group=='vitals':
                if identity is not None and all(pair is not None for pair in pairs):
                    self.vital_cache=(identity,values,pairs)
                for k,fraction,pair in zip(('hp','mp'),values,pairs):
                    count[k+('_exact' if pair is not None else '_fill_only' if fraction is not None else '_unreadable')]+=1
        return self.snapshot(policy)

    def report(self):
        return dict(counts={k:dict(v) for k,v in self.counts.items()},
                    scheduling=self.scheduler.report(),policy=dict(self.policy_counts),
                    deferred_groups=list(self.deferred_order),
                    reader_diagnostics={k:dict(v.diagnostic_counts) for k,v in self.readers.items()
                                        if isinstance(getattr(v,'diagnostic_counts',None),Counter)},
                    level_miss_evidence={k:v.level_misses.report() for k,v in self.readers.items()
                                         if isinstance(getattr(v,'level_misses',None),LevelMissEvidence)},
                    vital_cache=dict(enabled=self.cache_vitals,retained_bytes=len(self.vital_cache[0][-1]) if self.vital_cache is not None else 0,
                                     max_bytes=VITAL_CACHE_MAX_BYTES,scope='One exact successful player crop; not an independent decoder vote.'),
                    scope='Native scalar candidates only; no verified readings or attribution.')
