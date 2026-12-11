"""Windows window metadata only; no process handles, inputs or memory access."""
from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import os
from functools import lru_cache

@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    title: str
    width: int
    height: int
    window_class: str = ""

@lru_cache(maxsize=1)
def _user32_bindings():
    """Only immutable API bindings; no HWND, pixels or capture state cached."""
    user=ctypes.WinDLL('user32',use_last_error=True)
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    for name, args, result in [
        ('GetClassNameW', [wintypes.HWND,wintypes.LPWSTR,ctypes.c_int],ctypes.c_int),
        ('EnumWindows', [callback,wintypes.LPARAM],wintypes.BOOL),
        ('GetForegroundWindow', [], wintypes.HWND),
        ('GetWindowThreadProcessId', [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
        ('GetWindowTextLengthW', [wintypes.HWND], ctypes.c_int),
        ('GetWindowTextW', [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        ('IsWindow', [wintypes.HWND], wintypes.BOOL),
        ('IsWindowVisible', [wintypes.HWND], wintypes.BOOL),
        ('IsIconic', [wintypes.HWND], wintypes.BOOL),
        ('GetWindowRect', [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        ('GetWindow', [wintypes.HWND, wintypes.UINT], wintypes.HWND),
        ('GetClientRect', [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        ('ClientToScreen', [wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
    ]:
        f = getattr(user, name); f.argtypes = args; f.restype = result
    return user,callback

@lru_cache(maxsize=1)
def _dwm_binding():
    # Cache successful setup only; an unavailable optional DWM API can
    # be retried by the next Windows instance.
    dwm=ctypes.WinDLL('dwmapi',use_last_error=True).DwmGetWindowAttribute
    dwm.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
    dwm.restype=ctypes.c_long
    return dwm

class Windows:
    def __init__(self):
        if os.name != 'nt':
            raise RuntimeError('Window tracking requires Windows.')
        self.u,self.enum_callback=_user32_bindings()
        try:self.dwm=_dwm_binding()
        except (OSError,AttributeError):self.dwm=None
    def foreground(self):
        return self.u.GetForegroundWindow()
    def pid(self, hwnd):
        p = wintypes.DWORD()
        self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        return p.value
    def title(self, hwnd):
        n = self.u.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        self.u.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value
    def window_class(self,hwnd):
        buf=ctypes.create_unicode_buffer(256)
        self.u.GetClassNameW(hwnd,buf,len(buf))
        return buf.value
    def find_saved(self,data):
        from settings import select_match
        matches=[]
        @self.enum_callback
        def visit(h,_):
            if (self.usable(h) and self.pid(h)!=os.getpid() and self.title(h)==data["title"] and self.window_class(h)==data["window_class"]):
                geo=self.geometry(h)
                if geo and geo[2:]==(data["width"],data["height"]):
                    matches.append(Target(h,self.pid(h),data["title"],geo[2],geo[3],data["window_class"]))
            return True
        self.u.EnumWindows(visit,0)
        return select_match(matches,self.foreground())
    def minimized(self,hwnd):
        return bool(hwnd and self.u.IsWindow(hwnd) and self.u.IsIconic(hwnd))
    def usable(self, hwnd):
        return bool(hwnd and self.u.IsWindow(hwnd) and self.u.IsWindowVisible(hwnd) and not self.u.IsIconic(hwnd))
    def region_clear(self,hwnd,region):
        """Reject visible windows above the game that overlap the chat region."""
        dwm=self.dwm
        visited={hwnd};h=self.u.GetWindow(hwnd,3)
        while h:
            if h in visited or len(visited)>2048:return False
            visited.add(h)
            if self.usable(h):
                cloaked=wintypes.DWORD()
                hidden=bool(dwm and dwm(h,14,ctypes.byref(cloaked),ctypes.sizeof(cloaked))==0 and cloaked.value)
                if not hidden:
                    rect=wintypes.RECT()
                    if not self.u.GetWindowRect(h,ctypes.byref(rect)):return False
                    if intersects(region,(rect.left,rect.top,rect.right,rect.bottom)):return False
            h=self.u.GetWindow(h,3)
        return bool(self.usable(hwnd))
    def regions_clear(self,hwnd,regions):
        """One conservative Z-order traversal for a set of screen rectangles.

        None means the scan was incomplete, not proof of obstruction.
        No window metadata is retained beyond this call. The single-region
        desktop capture method deliberately remains unchanged.
        """
        if not regions:return {}
        result=dict.fromkeys(regions,True)
        visited={hwnd};h=self.u.GetWindow(hwnd,3)
        while h:
            if h in visited or len(visited)>2048:return None
            visited.add(h)
            if self.usable(h):
                cloaked=wintypes.DWORD()
                hidden=bool(self.dwm and self.dwm(h,14,ctypes.byref(cloaked),
                            ctypes.sizeof(cloaked))==0 and cloaked.value)
                if not hidden:
                    rect=wintypes.RECT()
                    if not self.u.GetWindowRect(h,ctypes.byref(rect)):return None
                    bounds=(rect.left,rect.top,rect.right,rect.bottom)
                    if bounds[2]<bounds[0] or bounds[3]<bounds[1]:return None
                    for name,region in regions.items():
                        if result[name] and intersects(region,bounds):result[name]=False
            h=self.u.GetWindow(h,3)
        return result if self.usable(hwnd) else None

    def geometry(self, hwnd):
        r = wintypes.RECT(); p = wintypes.POINT(0, 0)
        if not self.u.GetClientRect(hwnd, ctypes.byref(r)) or not self.u.ClientToScreen(hwnd, ctypes.byref(p)):
            return None
        return (p.x, p.y, r.right-r.left, r.bottom-r.top)
    def capture_frame_bounds(self,hwnd):
        """DWM extended frame in screen pixels; never guess invisible borders."""
        if self.dwm is None:return None
        rect=wintypes.RECT()
        if self.dwm(hwnd,9,ctypes.byref(rect),ctypes.sizeof(rect))!=0:return None
        if rect.right<=rect.left or rect.bottom<=rect.top:return None
        return (rect.left,rect.top,rect.right-rect.left,rect.bottom-rect.top)
    def bind_foreground(self):
        h = self.foreground()
        if not self.usable(h): raise RuntimeError('No usable foreground window.')
        pid, title, geo = self.pid(h), self.title(h), self.geometry(h)
        if not pid or pid == os.getpid() or not title or not geo or min(geo[2:]) < 100:
            raise RuntimeError('Focus the actual Lineage 2 game window, not the tracker or desktop.')
        if title.lower() in ('program manager', 'task switching'):
            raise RuntimeError('Focus the game window, not the desktop.')
        return Target(h, pid, title, geo[2], geo[3], self.window_class(h))


def intersects(region,bounds):
    x,y,r,b=bounds
    return x<region['left']+region['width'] and r>region['left'] and y<region['top']+region['height'] and b>region['top']

BACKGROUND_WAIT='Tracking time — game chat temporarily unreadable'

def capture_client_region(api,target,local,pause_on_blur=True):
    """Cheap client checks without opening a desktop capture context."""
    h = target.hwnd
    if not api.usable(h) or api.pid(h) != target.pid:
        if not pause_on_blur and api.minimized(h) is True and api.pid(h)==target.pid:
            return None, BACKGROUND_WAIT+' (minimised). Restore the game to read rewards.', False
        return None, 'Waiting — game window unavailable or minimised. Restore the game; rebind if it has restarted.', False
    focused=api.foreground()==h
    if pause_on_blur and not focused:
        return None, 'Paused — Lineage 2 is not focused. Return to the game to resume.', False
    geo = api.geometry(h)
    if not geo: return None, 'Paused — game window geometry unavailable.', False
    x, y, w, height = geo
    if (w, height) != (target.width, target.height):
        return None, 'Paused — game size changed. Restore its size or pause and edit bound areas.', False
    l,t,r,b = local['left'],local['top'],local['width'],local['height']
    if min(l,t)<0 or min(r,b)<=0 or l+r>w or t+b>height:
        return None, 'Paused — selected chat is outside the game client.', False
    region = dict(left=x+l, top=y+t, width=r, height=b)
    return region,None,focused

def visible_capture_region(api,target,region,desktop,focused):
    """Remaining desktop and background occlusion checks, unchanged."""
    if (region['left']<desktop['left'] or region['top']<desktop['top'] or
        region['left']+region['width']>desktop['left']+desktop['width'] or region['top']+region['height']>desktop['top']+desktop['height']):
        return None, 'Paused — chat is outside the visible desktop.'
    # The previous foreground-only tracker relied on the focused game and
    # calibrated client geometry. Full Z-order rectangle scans can mistake
    # transparent overlays for covering windows, even in a focused game.
    # Keep that conservative scan for actual background capture only.
    if not focused and not api.region_clear(target.hwnd,region):
        return None, BACKGROUND_WAIT+' (covered). Time continues; rewards resume when chat is visible.'
    return region, None

def capture_region(api, target, local, desktop, pause_on_blur=True):
    """Capture the calibrated focused client, or unobstructed background chat."""
    region,reason,focused=capture_client_region(api,target,local,pause_on_blur)
    if region is None:return None,reason
    return visible_capture_region(api,target,region,desktop,focused)


def capture_interruption(reason):
    """Fixed diagnostic labels; do not retain game/window titles or geometry."""
    if not reason:return 'geometry_changed_during_capture'
    if '(minimised)' in reason:return 'minimised'
    if '(covered)' in reason:return 'covered'
    if reason.startswith('Waiting — game window unavailable'):return 'window_unavailable'
    if reason.startswith('Paused — Lineage 2 is not focused'):return 'not_focused'
    if reason.startswith('Paused — game window geometry unavailable'):return 'geometry_unavailable'
    if reason.startswith('Paused — game size changed'):return 'size_changed'
    if reason.startswith('Paused — selected chat is outside'):return 'region_outside_client'
    if reason.startswith('Paused — chat is outside the visible desktop'):return 'region_outside_desktop'
    return 'other'

