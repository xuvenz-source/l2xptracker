"""Independent native overlays sharing one passive session."""
from hud_layout import panel_config,main_config,clean
from hud import HudFrame
import time
from preferences import read_preferences
from diagnostics import diagnostic
from presentation_guard import PresentationGuard
from performance_stats import performance

def load_position(key,*,snapshot=None):
    p=(read_preferences() if snapshot is None else snapshot).get(key)
    return tuple(p) if isinstance(p,list) and len(p)==2 and all(type(v) is int and v>=0 for v in p) else None
def load_loot_position(*,snapshot=None):return load_position('loot_hud_position',snapshot=snapshot)
def load_main_position(*,snapshot=None):return load_position('main_hud_position',snapshot=snapshot)
def load_vitals_position(*,snapshot=None):return load_position('vitals_hud_position',snapshot=snapshot)
def local_rect(hud,geo):
    if not hud.shown or not hud.position or not geo:return ()
    w,h=hud.dimensions()
    return (dict(left=hud.position[0]-geo[0],top=hud.position[1]-geo[1],width=w,height=h),)
class HudPair:
    def __init__(self,primary,loot,main=None,vitals=None):
        self.primary=primary;self.loot=loot;self.main=main;self.vitals=vitals;self.globes={};self.config=None;self.details=[];self.title='ADENA / LOOT';self.next_detail_paint=0
        self.panel_guard=PresentationGuard(self.panel_failed,self.panel_recovered)
    @property
    def preferred(self):return self.primary.preferred
    @preferred.setter
    def preferred(self,value):self.primary.preferred=value
    @property
    def placement(self):return self.primary.placement
    def dimensions(self):return self.primary.dimensions()
    def arm_placement(self):self.primary.arm_placement()
    def panels(self):return tuple(h for h in (self.main,self.primary,self.loot,self.vitals,*self.globes.values()) if h is not None)
    def _all_panels(self,operation,panels):
        # Always try every peer even if a native operation fails. Retain
        # the first error so the caller can still fail closed.
        first_error=None
        for h in panels:
            if h is None:continue
            try:getattr(h,operation)()
            except Exception as exc:
                diagnostic('HUD panel %s failed: %s',operation,self.panel_name(h),exc_info=True)
                if first_error is None:first_error=exc
        if first_error is not None:raise first_error

    def cancel_placement(self):
        self._all_panels('cancel_placement',self.panels())
    def hide(self):
        self._all_panels('hide',self.panels())
    def close(self):
        self._all_panels('close',(self.primary,self.loot,self.main,self.vitals,*self.globes.values()))
    def set_opacity(self,value):
        for h in self.panels():h.set_opacity(value)
    def configure_layout(self,config):
        self.config=clean(config)
        self.primary.configure_layout(panel_config(self.config,'progression'),'XP / SP')
        self.loot.configure_layout(panel_config(self.config,'loot'),self.title,len(self.details))
        if self.vitals:self.vitals.configure_layout(panel_config(self.config,'vitals'),'HP / MP')
        for kind,globe in self.globes.items():globe.configure_layout(self.config,kind.upper()+' GLOBE')
        if self.main:
            self.main.configure_layout(main_config(self.config),'MAIN HUD')
            visibility=dict(progression=self.config['show_xp'],loot=self.config['show_loot'])
            if self.vitals:visibility['vitals']=self.config['show_vitals']
            self.main.set_panel_visibility(visibility)
    def set_targets(self,monster,rows):
        title='ADENA / LOOT'+(' • '+monster if monster and rows else '')
        pending=getattr(self,'_target_pending',False)
        if rows==self.details and title==self.title and not pending:return
        geometry_changed=len(rows)!=len(self.details) or title!=self.title
        names_changed=[r[0] for r in rows]!=[r[0] for r in self.details]
        now=time.monotonic()
        if not (geometry_changed or names_changed or pending) and now<self.next_detail_paint:return
        # Commit the forecast snapshot only after the native layout and
        # redraw requests succeed. A partial failure must be retryable,
        # including when the desired rows revert to their previous values.
        self._target_pending=True
        desired=list(rows)
        if (geometry_changed or pending) and self.config is not None:
            self.loot.configure_layout(panel_config(self.config,'loot'),title,len(desired))
        self.loot.detail_rows=desired
        if self.loot.hwnd:self.loot.u.InvalidateRect(self.loot.hwnd,None,False)
        self.details=desired;self.title=title
        self.next_detail_paint=now+1
        self._target_pending=False
    def panel_failed(self,name,error):
        diagnostic('HUD panel failed: %s',name,exc_info=True)

    def panel_recovered(self,name):
        diagnostic('HUD panel recovered: %s',name)

    def panel_name(self,h):
        for name,panel in (('Main controls',self.main),('XP / SP',self.primary),('Adena / Loot',self.loot),('HP / MP',self.vitals)):
            if panel is h:return name
        return next((kind.upper()+' globe' for kind,panel in self.globes.items() if panel is h),'HUD')

    def update(self,api,target,chat,running,*args,protected=(),**kwargs):
        # A group already known to be off-focus cannot display any panel
        # in this tick. Defer a possible mid-tick focus regain until the
        # next poll. A positive preflight never replaces individual checks.
        rejected=bool(running and target and api.foreground()!=target.hwnd)
        if running and target:performance.record_hud_focus_frame(rejected)
        frame=HudFrame(foreground_rejected=rejected)
        panels=self.panels()
        # Hide disabled panels first, so stale rectangles never block placement.
        active={self.primary:running and self.config['show_xp'],self.loot:running and self.config['show_loot']}
        if self.main:active[self.main]=running
        detached=self.config['vital_style']=='Globes' and bool(self.globes)
        if self.vitals:active[self.vitals]=running and self.config['show_vitals'] and not detached
        for kind,globe in self.globes.items():
            active[globe]=running and self.config['show_vitals'] and detached and kind in self.config['enabled']
        first_error=None
        for h in panels:
            if not active[h]:
                # Even a failed placement cancellation must not skip hiding
                # this panel or the remaining disabled peers.
                operations=('cancel_placement','hide') if h in self.globes.values() else ('hide',)
                for operation in operations:
                    try:getattr(h,operation)()
                    except Exception as exc:
                        diagnostic('HUD inactive panel %s failed: %s',operation,self.panel_name(h),exc_info=True)
                        if first_error is None:first_error=exc
        if first_error is not None:raise first_error
        # Group geometry is used solely for peer protection. A lone active
        # panel with no visible peer needs only its own native geometry
        # validation in Hud.update. Never reuse this as a positive guard.
        active_count=sum(bool(active[h]) for h in panels)
        peer_possible=active_count>1 or (active_count==1 and any(not active[h] and h.shown for h in panels))
        geo=api.geometry(target.hwnd) if running and target and not rejected and peer_possible else None
        # Main controls get first placement priority. Each later panel protects
        # the rectangles already placed (and existing visible peer positions).
        for h in panels:
            if active[h]:
                others=tuple(r for other in panels if other is not h for r in local_rect(other,geo)) if geo else ()
                if not self.panel_guard.run(self.panel_name(h),h.update,api,target,chat,True,*args,protected=(*protected,*others),frame=frame,**kwargs):
                    # A failed panel must not leave an overlay covering the game.
                    # If hiding fails, let the outer HUD handler fail closed.
                    h.hide()
