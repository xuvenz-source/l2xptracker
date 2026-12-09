"""Independent, per-pixel-alpha, click-through resource globe."""
from hud import Hud
from performance_stats import performance
from preferences import validate_hud_opacity
from ornate_globe import render_globe,with_move_bar,MOVE_BAR_HEIGHT
from vital_globes import fill_steps
from layered_globe import setup,present,LayeredSurface

class GlobeHud(Hud):
    standalone_globe=True
    def __init__(self,*args,**kwargs):
        self.surface_key=None;self.editing=False;self.saved_preferred=None
        super().__init__(*args,**kwargs)
        try:
            setup(self.u,self.g)
            self.alpha_surface=LayeredSurface(self.g)
        except Exception:self.close();raise
    def set_opacity(self,percent):
        # UpdateLayeredWindow owns alpha. Calling SetLayeredWindowAttributes
        # on this HWND would prevent subsequent per-pixel-alpha updates.
        self.opacity=validate_hud_opacity(percent)
    def dimensions(self):
        w,h=super().dimensions()
        return w,h+(MOVE_BAR_HEIGHT if getattr(self,'editing',False) else 0)
    def begin_move(self):
        if self.editing:return
        self.saved_preferred=self.preferred
        # Preferences store the globe origin, not the temporary toolbar.
        # Start at the actual visible position, even after safe-placement fallback.
        origin=self.preferred
        if self.shown and self.position and self.drag_context:
            geo=self.drag_context[0]
            origin=(self.position[0]-geo[0],self.position[1]-geo[1])
        self.preferred=(origin[0],max(0,origin[1]-MOVE_BAR_HEIGHT)) if origin is not None else None
        self.editing=True;self.locked=False;self.surface_key=None
    def finish_drag(self):
        # Base finish_drag is a no-op without an active drag. Avoid
        # temporarily replacing a callback on every passive hide/poll.
        if self.drag is None:return
        # Drag release updates the draft. Only the lock commits it.
        callback=self.on_move
        if getattr(self,'editing',False):self.on_move=None
        try:super().finish_drag()
        finally:self.on_move=callback
    def end_move(self,save=True):
        if not getattr(self,'editing',False):return
        self.finish_drag()
        if save:
            origin=self.preferred
            if self.shown and self.position and self.drag_context:
                geo=self.drag_context[0]
                origin=(self.position[0]-geo[0],self.position[1]-geo[1])
            self.preferred=(origin[0],origin[1]+MOVE_BAR_HEIGHT) if origin is not None else self.saved_preferred
        else:self.preferred=self.saved_preferred
        self.editing=False;self.locked=True;self.surface_key=None
        self.saved_preferred=None
        self.set_interactive(False)
        if save and self.preferred is not None and self.on_move:self.on_move(self.preferred)
    def cancel_placement(self):
        super().cancel_placement()
        self.end_move(save=False)
    def lock_hit(self,point):
        if not getattr(self,'editing',False):return False
        w,_=self.dimensions()
        return self.hit_rect(point,(w-26,0,w,MOVE_BAR_HEIGHT))
    def body_hit(self,point):
        if not getattr(self,'editing',False):return False
        w,_=self.dimensions()
        return self.hit_rect(point,(0,0,w-26,MOVE_BAR_HEIGHT))
    def passive_pointer(self):
        # Retain the full native input path for move/placement or residual
        # press state. Never skip a pending drag or capture release.
        return (not getattr(self,'editing',False) and self.locked
                and self.placement is None and self.drag is None
                and not any(getattr(self,k,False) for k in
                            ('native_drag','press_handled','pause_pressed','native_released','interactive')))
    def wants_input(self,point):
        return bool(getattr(self,'editing',False) and (self.drag is not None or self.lock_hit(point) or self.body_hit(point)))
    def handle_press(self,point):
        if not getattr(self,'editing',False) or self.press_handled:return
        self.press_handled=True
        if self.lock_hit(point):self.end_move()
        elif self.body_hit(point):self.begin_drag(point)
    def paint_buffered(self,dc):
        # WM_PAINT is acknowledged by the parent; ULW supplies the pixels.
        return
    def release_alpha_surface(self):
        surface=getattr(self,'alpha_surface',None)
        if surface is not None:return surface.release()
        return True
    def hide(self):
        if self.shown:self.surface_key=None
        self.release_alpha_surface()
        super().hide()
    def close(self):
        released=self.release_alpha_surface()
        super().close()
        # Base close destroys the window and releases unrelated handles.
        # Preserve the owner if alpha cleanup still needs a retry.
        surface=getattr(self,'alpha_surface',None)
        if released is False and surface is not None and surface.buffer is not None:
            raise RuntimeError('Could not release globe alpha surface')

    def wndproc(self,h,msg,wp,lp):
        if msg in (0x1A,0x1D,0x7E,0x2E0,0x82):
            self.surface_key=None
            self.release_alpha_surface()
        return super().wndproc(h,msg,wp,lp)

    def update(self,*args,**kwargs):
        super().update(*args,**kwargs)
        if self.shown and self.hwnd:self.present_surface()
    def present_surface(self):
        g=self.layout;kind=g['cells'][0][0];d=g['orb_diameter']
        values=getattr(self,'widget_values',{})
        _,value=values.get(kind,(kind.upper(),'—'))
        fraction=values.get(kind+'_fill')
        editing=getattr(self,'editing',False)
        key=(kind,d,fill_steps(fraction),value,self.opacity,editing)
        previous=self.surface_key
        surface=getattr(self,'alpha_surface',None)
        hwnd=self.hwnd
        # A native display/DPI notification can retire the DIB while a
        # presentation is in flight. Never skip a retry for an unready DIB.
        if key==previous and (surface is None or surface.ready is not False):return
        # Invalidate before any native call: a failed update must not make
        # a return to the old opacity look like an already presented frame.
        self.surface_key=None
        if previous is not None and previous[:4]==key[:4] and previous[5]==editing and surface is not None:
            # Only global opacity changed; DIB pixels, labels, dimensions
            # and edit toolbar are identical to the last successful upload.
            with performance.timed('hud_globe_present'):
                reused=surface.present_existing(self.u,self.hwnd,self.opacity)
            # A synchronous native callback may hide or destroy this
            # window during the opacity upload. Do not publish again.
            if self.hwnd!=hwnd or not getattr(self,'shown',True):return
            if reused is True:
                self.surface_key=key
                return
        with performance.timed('hud_globe_render'):
            image=render_globe(kind,d,fraction,value)
            if editing:image=with_move_bar(image,kind)
        with performance.timed('hud_globe_present'):
            present(self.u,self.g,self.hwnd,image,self.opacity,surface=surface)
        if self.hwnd==hwnd and getattr(self,'shown',True) and (surface is None or surface.ready is not False):self.surface_key=key
