"""Present a premultiplied 32-bit surface through Win32 UpdateLayeredWindow."""
import ctypes as c
from ctypes import wintypes as w
from ornate_globe import premultiplied_bgra
from performance_stats import performance
from diagnostics import diagnostic

class BitmapInfoHeader(c.Structure):
    _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),('image_size',w.DWORD),('xppm',w.LONG),('yppm',w.LONG),('used',w.DWORD),('important',w.DWORD)]

class Blend(c.Structure):
    _fields_=[('op',c.c_ubyte),('flags',c.c_ubyte),('alpha',c.c_ubyte),('format',c.c_ubyte)]

def setup(user,gdi):
    H=w.HANDLE
    user.UpdateLayeredWindow.argtypes=[H,H,c.POINTER(w.POINT),c.POINTER(w.SIZE),H,c.POINTER(w.POINT),w.DWORD,c.POINTER(Blend),w.DWORD]
    user.UpdateLayeredWindow.restype=w.BOOL
    gdi.CreateDIBSection.argtypes=[H,c.POINTER(BitmapInfoHeader),w.UINT,c.POINTER(c.c_void_p),H,w.DWORD]
    gdi.CreateDIBSection.restype=H

class LayeredSurface:
    """One owned DIB/DC per visible globe; only reuse its last successful upload."""
    def __init__(self,gdi):
        self.gdi=gdi
        self.buffer=None
        self.ready=False
        self._showing=False;self._retire_pending=False

    def release(self):
        self.ready=False
        # UpdateLayeredWindow can synchronously dispatch a native message.
        # Retire the selected DIB only after its selection is restored.
        if self._showing:
            self._retire_pending=True
            return False
        buffer=self.buffer
        if buffer is None:return True
        _,dc,bitmap,_=buffer
        # No further pixel access after retirement, even if release fails.
        self.buffer=(None,dc,bitmap,None)
        try:
            if dc:
                if not self.gdi.DeleteDC(dc):return False
                self.buffer=(None,None,bitmap,None)
            if bitmap and not self.gdi.DeleteObject(bitmap):return False
        except Exception:
            diagnostic('Globe alpha surface release failed',exc_info=True)
            return False
        self.buffer=None
        return True

    def allocate(self,size):
        if self._showing:raise RuntimeError('Globe surface presentation in progress')
        if self.buffer is not None and self.buffer[0]==size:return self.buffer
        with performance.timed('hud_alpha_alloc'):
            return self._allocate(size)

    def _allocate(self,size):
        if not self.release():raise RuntimeError('Could not release previous globe surface')
        width,height=size
        g=self.gdi
        dc=g.CreateCompatibleDC(None)
        if not dc:raise RuntimeError('Could not create globe surface DC')
        bitmap=None
        try:
            header=BitmapInfoHeader(c.sizeof(BitmapInfoHeader),width,-height,1,32,0,width*height*4,0,0,0,0)
            data=c.c_void_p()
            bitmap=g.CreateDIBSection(dc,c.byref(header),0,c.byref(data),None,0)
            if not bitmap or not data.value:raise RuntimeError('Could not create globe alpha bitmap')
            self.buffer=(size,dc,bitmap,data)
            return self.buffer
        finally:
            if self.buffer is None:
                self.buffer=(None,dc,bitmap,None)
                self.release()

    def _show(self,user,hwnd,opacity):
        size,dc,bitmap,_=self.buffer
        self._showing=True
        try:
            old=self.gdi.SelectObject(dc,bitmap)
            invalid=c.c_void_p(-1).value
            if not old or old==invalid:raise RuntimeError('Could not select globe bitmap')
            try:
                dimensions=w.SIZE(*size);origin=w.POINT(0,0)
                blend=Blend(0,0,round(255*opacity/100),1)
                if not user.UpdateLayeredWindow(hwnd,None,None,c.byref(dimensions),dc,c.byref(origin),0,c.byref(blend),2):
                    raise RuntimeError('Could not present globe alpha surface')
            finally:
                restored=self.gdi.SelectObject(dc,old)
                if not restored or restored==invalid:raise RuntimeError('Could not restore globe bitmap selection')
        finally:
            self._showing=False
            if self._retire_pending:
                self._retire_pending=False
                self.release()

    def present(self,user,hwnd,image,opacity):
        if self._showing:raise RuntimeError('Globe surface presentation in progress')
        self.ready=False
        try:
            pixels=premultiplied_bgra(image)
            buffer=self.allocate(image.size)
            _,_,_,data=buffer
            c.memmove(data,pixels,len(pixels))
            self._show(user,hwnd,opacity)
            self.ready=self.buffer is buffer
        except Exception:
            self.release()
            raise

    def present_existing(self,user,hwnd,opacity):
        """Republish a successful DIB upload with a new global alpha only.

        Callers must establish that every pixel is unchanged. A released,
        newly allocated or failed surface requires a complete fresh upload.
        """
        if self._showing or not self.ready or self.buffer is None:return False
        buffer=self.buffer
        try:
            self._show(user,hwnd,opacity)
            return self.ready and self.buffer is buffer
        except Exception:
            self.release()
            raise


def present(user,gdi,hwnd,image,opacity,surface=None):
    """Present using an optional owned surface; standalone callers clean up."""
    if surface is not None:
        surface.present(user,hwnd,image,opacity)
        return
    surface=LayeredSurface(gdi)
    try:surface.present(user,hwnd,image,opacity)
    finally:surface.release()
