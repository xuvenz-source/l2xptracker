"""Session-owned auxiliary native recognition and latest-only scalar handoff.

No extra capture source, OCR, Tk calls or reward authority. The current
experimental session supplies scalar HUD candidates and target diagnostics.
"""
from dataclasses import dataclass,field
from threading import Lock
import time
from multi_capture_trial import calibrated_regions
from native_region_candidates import NativeRegionCandidates,candidate_readers
from native_target_continuity import NativeTargetContinuity
from native_character import CharacterCandidateContinuity
from native_target_reward_audit import ReceiptClock
from native_region_scheduler import DEFAULT_GROUPS,finite
from window_capture import MAX_AGE
from vitals import clean_vitals
from window_capture_test import observation_state,observation_states
from performance_stats import performance


class CandidateMailbox:
    def __init__(self):
        self.lock=Lock();self.latest={};self.closed=False

    def publish(self,candidates):
        # Adapter already strips pixels. Reject accidental raw delivery.
        if len(candidates)>3 or any(c.delivery.crops is not None for c in candidates.values()):
            raise ValueError('Invalid scalar snapshot')
        with self.lock:
            if not self.closed:self.latest=dict(candidates)

    def read(self,revision,now):
        with self.lock:
            if self.closed:return {}
            if not finite(now):return {}
            # An older UI tick may read after a newer owner publication.
            # Do not evict newer receipts or a different capture revision.
            for k,c in tuple(self.latest.items()):
                if c.delivery.revision==revision and now-c.delivery.received_at>MAX_AGE:
                    self.latest.pop(k,None)
            return {k:c for k,c in self.latest.items() if c.delivery.revision==revision
                    and 0<=now-c.delivery.received_at<=MAX_AGE}

    def close(self):
        with self.lock:self.closed=True;self.latest.clear()


@dataclass
class NativeRegionPlan:
    regions:dict
    readers:dict
    mailbox:CandidateMailbox=field(default_factory=CandidateMailbox)
    target:object=None
    vitals_layout:object=None
    completed_target_intervals:object=None  # detached local-only trace after owner shutdown
    completed_target_track:object=None
    session_id:object=None


def prepare_region_plan(target,chat,status,saved):
    regions=calibrated_regions(target,chat,status,saved)
    # This plan is created only for the existing opt-in diagnostic session.
    readers=candidate_readers(target,regions,status,saved,level_evidence=True)
    if not readers:return None
    needed={'chat'}|{r for group in readers for r in DEFAULT_GROUPS[group][0]}
    layout=clean_vitals(status.get('vitals'),target.width,target.height) if 'vitals' in readers else None
    return NativeRegionPlan({k:dict(v) for k,v in regions.items() if k in needed},readers,
                            target=target,vitals_layout=layout)


class NativeRegionSession:
    def __init__(self,plan,api,target,chat,halt,gate,*,clock=time.monotonic,
                 context=observation_state):
        self.plan=plan;self.api=api;self.target=target;self.chat=dict(chat)
        self.halt=halt;self.gate=gate;self.clock=clock;self.context=context
        self.adapter=NativeRegionCandidates(plan.regions,plan.readers,clock=clock,cache_vitals=True)
        self.failed=False
        self.target_continuity=NativeTargetContinuity() if 'target' in plan.readers else None
        self.character_continuity=CharacterCandidateContinuity() if 'character' in plan.readers else None
        self.reward_clock=ReceiptClock(clock) if self.target_continuity is not None else None
        if self.reward_clock is not None:self.reward_clock.check()

    def contexts(self):
        with performance.timed('native_region_context'):
            regions={name:rect for name,rect in self.plan.regions.items() if name!='chat'}
            return observation_states(self.api,self.target,regions,context=self.context)

    def policy(self):
        paused,revision,focus,target,chat=self.gate.capture_context(self.target,self.chat)
        contexts=self.contexts()
        if focus:
            contexts={k:v if v=='focused' else 'uncertain' for k,v in contexts.items()}
        return revision,contexts,not (paused or self.halt.is_set() or
                                     target!=self.target or chat!=self.chat)

    def advance(self,poll,revision,before,*,should_yield=None):
        if self.failed:return
        if self.reward_clock is not None:self.reward_clock.check()
        current,after,eligible=self.policy()
        contexts={k:v if before.get(k)==v else 'uncertain' for k,v in after.items()}
        with performance.timed('native_region_dispatch'):
            values=self.adapter.advance(poll,revision,contexts,self.policy,
                                        eligible=eligible and current==revision,should_yield=should_yield)
        # Policy queries and recognition are outside the gate lock. Only
        # publish scalar data under the exact unchanged capture revision.
        with self.gate.lock:
            if self.halt.is_set() or not self.gate.accepts(revision):
                self.interrupt();return
            if self.target_continuity is not None:
                self.target_continuity.observe(values.get('target'),self.clock())
            if self.character_continuity is not None:
                self.character_continuity.observe(values.pop('character',None),
                    self.adapter.scheduler.current.get('character'),self.clock())
            self.plan.mailbox.publish(values)

    def interrupt(self):
        if self.reward_clock is not None:self.reward_clock.check()
        self.adapter.interrupt()
        if self.target_continuity is not None:self.target_continuity.interrupt()
        if self.character_continuity is not None:self.character_continuity.interrupt()
        self.plan.mailbox.publish({})

    def disable(self):
        self.failed=True
        self.interrupt()

    def close(self):
        # Disable UI delivery even if optional diagnostic finalisation fails.
        try:
            self.adapter.interrupt()
            if self.target_continuity is not None:
                self.target_continuity.interrupt()
                self.plan.completed_target_intervals=self.target_continuity.snapshot()
                self.reward_clock.check()
                track=self.target_continuity.track
                # Only depletion windows are needed for the post-session audit.
                self.plan.completed_target_track=dict(track=track.reward_snapshot(),origin=track.origin,
                                                      anchor=self.reward_clock.snapshot())
            if self.character_continuity is not None:self.character_continuity.interrupt()
        except Exception:
            self.failed=True
            self.plan.completed_target_intervals=None
            self.plan.completed_target_track=None
            raise
        finally:self.plan.mailbox.close()

    def report(self):
        result=dict(self.adapter.report(),failed=self.failed)
        if self.target_continuity is not None:result['target_continuity']=self.target_continuity.report()
        if self.character_continuity is not None:result['character_continuity']=self.character_continuity.report()
        return result
