"""Native progression fallback for obstructed calibrated status areas.

Owned by the UI thread. Existing Progress.observe remains the authority for
unusual changes; each physical delivery may contribute at most one vote.
No archive, reward, capture or OCR calls.
"""
from decimal import Decimal
from leveling import binding_for,XP
from native_region_session import NativeRegionPlan
from native_region_scheduler import VALID_CONTEXTS
from window_capture_test import observation_state

MAX_CONFIRMATION_GAP=2.5


def native_progress_policy(app,config,*,context=observation_state):
    plan=getattr(app,'native_region_plan',None)
    if (getattr(app,'session_native_chat',False) is not True
            or not isinstance(plan,NativeRegionPlan) or 'progress' not in plan.readers
            or config.get('mode')!='auto' or not app.running or app.selecting
            or not app.target or app.halt.is_set()):
        return None
    try:
        target=app.target
        if target!=plan.target or config.get('binding')!=binding_for(target):return None
        if any(config.get('regions',{}).get(k)!=plan.regions.get(k)
               for k in ('level','percent')):return None
        paused,revision,focus,bound,chat=app.pause_gate.capture_context(target,plan.regions['chat'])
        if paused or focus or bound!=target or chat!=plan.regions['chat']:return None
        contexts=tuple(context(app.api,target,plan.regions[k]) for k in ('level','percent'))
        if ('background_obstructed' not in contexts
                or any(v not in VALID_CONTEXTS for v in contexts)):return None
        return plan,revision,contexts
    except Exception:return None


class NativeProgressFeed:
    def __init__(self):
        self.key=None;self.last_token=None;self.last_received=None
        self.confirmed=False

    def reset(self,progress):
        self.key=None;self.last_token=None;self.last_received=None
        self.confirmed=False;progress.candidate=None

    def consume(self,app,config,progress,now,policy,*,context=observation_state):
        if policy is None:return None
        plan,revision,contexts=policy
        candidate=plan.mailbox.read(revision,now).get('progress')
        if self.last_received is not None and now-self.last_received>MAX_CONFIRMATION_GAP:
            progress.candidate=None;self.confirmed=False
        if candidate is None:return None
        d=candidate.delivery
        if d.contexts!=contexts:return None
        key=(id(plan),app.run_id,revision,d.epoch,d.generation,d.continuity,contexts,config.get('cap'))
        if key!=self.key:
            self.reset(progress);self.key=key
        if self.last_token is not None and d.token<=self.last_token:return None
        # A baseline or a receipt gap cannot confirm an earlier unusual value.
        if (d.baseline or self.last_received is not None and
                not 0<d.received_at-self.last_received<=MAX_CONFIRMATION_GAP):
            progress.candidate=None;self.confirmed=False
        level,pct=candidate.values
        cap=config.get('cap')
        if (type(cap) is not int or not 1<=cap<=len(XP) or type(level) is not int
                or not 1<=level<=cap or not isinstance(pct,Decimal)
                or not pct.is_finite() or not Decimal(0)<=pct<=Decimal(100)):
            self.last_token=d.token;progress.candidate=None;self.confirmed=False
            return None
        if native_progress_policy(app,config,context=context)!=policy:return None
        with app.pause_gate.lock:
            if not app.pause_gate.accepts(revision) or app.halt.is_set():return None
            latest=plan.mailbox.read(revision,now).get('progress')
            if latest is None or latest.delivery.token!=d.token:return None
            self.last_token=d.token;self.last_received=d.received_at
            accepted=progress.observe(level,pct,cap,now=d.received_at)
            self.confirmed=bool(accepted)
            return level,pct,accepted
