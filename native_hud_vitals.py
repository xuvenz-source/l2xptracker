"""Experimental native fallback for the existing HP/MP presentation.

No desktop reading replacement, exact number inference, new capture or
mutation of the monitor's caches. A current UI calibration must still match
the detached session plan. Manual pause retains ordinary desktop behaviour.
"""
from vitals import display_value,clean_vitals
from leveling import binding_for
from native_region_session import NativeRegionPlan
from native_region_candidates import checked_pair
from window_capture_test import observation_state


def supplement_vitals(app,config,now,values,readings,*,context=observation_state,require_exact_background=False):
    """Return display values/readings and the set of native-sourced bars."""
    plan=getattr(app,'native_region_plan',None)
    if (getattr(app,'session_native_chat',False) is not True
            or not isinstance(plan,NativeRegionPlan) or 'vitals' not in plan.readers
            or not app.running or app.selecting or not app.target
            or getattr(app,'halt',None) is None or app.halt.is_set()
            or all(readings.get(k,(None,None))[0] is not None for k in ('hp','mp'))):
        return values,readings,set()
    try:
        target=app.target
        if target!=plan.target or config.get('binding')!=binding_for(target):
            return values,readings,set()
        layout=clean_vitals(config.get('vitals'),target.width,target.height)
        if layout is None or layout!=plan.vitals_layout:
            return values,readings,set()
        gate=app.pause_gate
        paused,revision,focus,bound,chat=gate.capture_context(target,plan.regions['chat'])
        if paused or bound!=target or chat!=plan.regions['chat']:return values,readings,set()
        # Query only when a fresh native candidate could actually help.
        candidate=plan.mailbox.read(revision,now).get('vitals')
        if candidate is None:return values,readings,set()
        if require_exact_background and (candidate.delivery.contexts!=('background_obstructed',)
                or len(candidate.values)!=2 or len(candidate.pairs)!=2
                or any(checked_pair(p,f) is None for f,p in zip(candidate.values,candidate.pairs))):
            return values,readings,set()
        state=context(app.api,target,layout['frame'])
        if (candidate.delivery.contexts!=(state,) or (focus and state!='focused')):
            return values,readings,set()
        with gate.lock:
            if not gate.accepts(revision) or app.halt.is_set():
                return values,readings,set()
            latest=plan.mailbox.read(revision,now).get('vitals')
            if latest is None or latest.delivery.token!=candidate.delivery.token:
                return values,readings,set()
            result=dict(values);merged=dict(readings);used=set()
            for k,fraction,pair in zip(('hp','mp'),candidate.values,candidate.pairs):
                if fraction is None or merged.get(k,(None,None))[0] is not None:continue
                pair=checked_pair(pair,fraction)
                merged[k]=(fraction,pair)
                result[k]=(k.upper(),display_value(fraction,pair))
                used.add(k)
            return result,merged,used
    except Exception:
        # Native supplementation must never disrupt ordinary HUD rendering.
        return values,readings,set()


def native_vitals_covers_desktop(app,config,now,*,context=observation_state):
    """Veto desktop work only with both exact pairs in a covered frame.

    The caller must still revalidate the native result when rendering.
    Desktop monitoring resumes immediately when the witness disappears.
    """
    _,readings,used=supplement_vitals(app,config,now,{}, {},context=context,
                                     require_exact_background=True)
    return used=={'hp','mp'} and all(readings[k][1] is not None for k in used)
