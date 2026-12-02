import ctypes as c
import unittest
from unittest.mock import Mock,patch
import numpy as np
from PIL import Image
from ornate_globe import render_globe,text_lines,premultiplied_bgra
from layered_globe import present,Blend,LayeredSurface
from globe_hud import GlobeHud
from hud_layout import geometry

class OrnateGlobeTests(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(text_lines('449/505 - 89%'),('89%','449 / 505'))
        self.assertEqual(text_lines('— - ~31%'),('~31%','—'))
        self.assertEqual(text_lines('58/187'),('58 / 187',))
        self.assertEqual(text_lines('31%'),('31%',))
    def test_transparent_scaled_render_and_fill(self):
        for d in (80,120,240):
            im=render_globe('hp',d,.89,'449/505 - 89%')
            a=np.asarray(im)
            self.assertEqual(im.size,(d,d))
            self.assertEqual(im.mode,'RGBA')
            self.assertEqual(a[0,0,3],0)
            self.assertEqual(a[d//2,d//2,3],255)
            self.assertTrue(np.any((a[:,:,3]>0)&(a[:,:,3]<255)))
        full=np.asarray(render_globe('mp',120,1,'100%'))
        empty=np.asarray(render_globe('mp',120,0,'0%'))
        partial=np.asarray(render_globe('mp',120,.31,'31%'))
        self.assertGreater(int(full[34,60,2]),int(empty[34,60,2])+25)
        self.assertGreater(int(partial[89,60,2]),int(empty[89,60,2])+25)
        self.assertLess(abs(int(partial[34,60,2])-int(empty[34,60,2])),5)
        self.assertFalse(np.array_equal(empty,np.asarray(render_globe('mp',120,None,'—'))))
    def test_premultiplication(self):
        im=Image.new('RGBA',(2,1));im.putdata([(200,100,50,128),(255,100,20,0)])
        self.assertEqual(premultiplied_bgra(im),bytes((25,50,100,128,0,0,0,0)))
    def test_native_surface_cleanup(self):
        u,g=Mock(),Mock();g.CreateCompatibleDC.return_value=10;g.CreateDIBSection.return_value=20;g.SelectObject.return_value=30
        memory=c.create_string_buffer(16)
        def dib(dc,header,usage,data,section,offset):
            c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory);return 20
        g.CreateDIBSection.side_effect=dib
        im=Image.new('RGBA',(2,2),(200,100,50,128))
        u.UpdateLayeredWindow.return_value=True
        present(u,g,3,im,80)
        args=u.UpdateLayeredWindow.call_args.args
        self.assertEqual(args[-1],2)
        self.assertEqual(c.cast(args[-2],c.POINTER(Blend)).contents.alpha,204)
        self.assertEqual(memory.raw,bytes((25,50,100,128))*4)
        g.SelectObject.assert_called_with(10,30);g.DeleteObject.assert_called_with(20);g.DeleteDC.assert_called_with(10)
        u.UpdateLayeredWindow.return_value=False
        with self.assertRaises(RuntimeError):present(u,g,3,im,80)
        self.assertEqual(g.DeleteDC.call_count,2)
    def test_surface_refresh_only_on_change(self):
        h=GlobeHud.__new__(GlobeHud);h.layout=geometry({},'HP GLOBE')
        h.widget_values={'hp':('HP','89%'),'hp_fill':.89};h.opacity=92;h.surface_key=None
        h.u=Mock();h.g=Mock();h.hwnd=3
        with patch('globe_hud.present') as show:
            h.present_surface();h.present_surface()
            self.assertEqual(show.call_count,1)
            h.opacity=100;h.present_surface()
            self.assertEqual(show.call_count,2)

    def test_native_surface_reuses_allocation_but_updates_pixels_and_alpha(self):
        u,g=Mock(),Mock()
        g.CreateCompatibleDC.return_value=10
        g.CreateDIBSection.return_value=20
        g.SelectObject.return_value=30
        memory=c.create_string_buffer(24)
        def dib(dc,header,usage,data,section,offset):
            c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory)
            return 20
        g.CreateDIBSection.side_effect=dib
        u.UpdateLayeredWindow.return_value=True
        surface=LayeredSurface(g)
        first=Image.new('RGBA',(2,2),(200,100,50,128))
        second=Image.new('RGBA',(2,2),(255,100,20,255))
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        with patch('layered_globe.performance',stats):
            surface.present(u,3,first,80)
            self.assertEqual(memory.raw[:16],bytes((25,50,100,128))*4)
            surface.present(u,3,second,100)
        self.assertEqual(stats.operation('hud_alpha_alloc')['calls'],1)
        self.assertEqual(memory.raw[:16],bytes((20,100,255,255))*4)
        g.CreateCompatibleDC.assert_called_once_with(None)
        g.CreateDIBSection.assert_called_once()
        self.assertEqual(u.UpdateLayeredWindow.call_count,2)
        g.DeleteDC.assert_not_called()
        surface.present(u,3,Image.new('RGBA',(3,2)),90)
        self.assertEqual(g.CreateCompatibleDC.call_count,2)
        g.DeleteDC.assert_called_once_with(10)
        surface.release();surface.release()
        self.assertEqual(g.DeleteDC.call_count,2)
        self.assertEqual(g.DeleteObject.call_count,2)

    def test_native_surface_releases_on_failed_presentation_or_restore(self):
        for failure in ('present','restore'):
            with self.subTest(failure=failure):
                u,g=Mock(),Mock()
                g.CreateCompatibleDC.return_value=10
                memory=c.create_string_buffer(16)
                def dib(dc,header,usage,data,section,offset):
                    c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory)
                    return 20
                g.CreateDIBSection.side_effect=dib
                g.SelectObject.side_effect=[30,0 if failure=='restore' else 20]
                u.UpdateLayeredWindow.return_value=failure!='present'
                surface=LayeredSurface(g)
                with self.assertRaises(RuntimeError):
                    surface.present(u,3,Image.new('RGBA',(2,2)),100)
                self.assertIsNone(surface.buffer)
                g.DeleteDC.assert_called_once_with(10)
                g.DeleteObject.assert_called_once_with(20)
                self.assertLess(g.mock_calls.index(unittest.mock.call.DeleteDC(10)),
                                g.mock_calls.index(unittest.mock.call.DeleteObject(20)))

    def test_globe_surface_lifecycle_releases_resources(self):
        h=GlobeHud.__new__(GlobeHud)
        h.alpha_surface=Mock();h.shown=True;h.surface_key=('visible',)
        with patch('hud.Hud.hide'),patch('hud.Hud.close'),patch('hud.Hud.wndproc',return_value=0):
            h.hide()
            self.assertIsNone(h.surface_key)
            h.alpha_surface.release.assert_called_once()
            h.surface_key=('visible',)
            h.wndproc(3,0x7e,0,0)
            self.assertIsNone(h.surface_key)
            self.assertEqual(h.alpha_surface.release.call_count,2)
            h.close()
            self.assertEqual(h.alpha_surface.release.call_count,3)

    def test_cache_diagnostics_count_reuse_without_creating_images(self):
        from ornate_globe import cache_summary,art_layers,liquid_layer,_render
        before=cache_summary()
        self.assertEqual(set(before),{'art','liquid','rendered','font'})
        self.assertEqual(before,cache_summary())
        render_globe('hp',83,.37,'37%')
        first=cache_summary()
        render_globe('hp',83,.37,'37%')
        after=cache_summary()
        self.assertEqual(after['rendered']['hits'],first['rendered']['hits']+1)
        self.assertEqual(after['art'],first['art'])
        for stats in after.values():
            self.assertLessEqual(stats['entries'],stats['capacity'])

    def test_neutral_globes_share_cache_without_sharing_coloured_fill(self):
        from ornate_globe import cache_summary,liquid_layer,_render
        _render.cache_clear();liquid_layer.cache_clear()
        for fraction,label in ((None,'—'),(0,'0%')):
            hp=render_globe('hp',240,fraction,label)
            first=cache_summary()
            mp=render_globe('mp',240,fraction,label)
            second=cache_summary()
            self.assertIs(hp,mp)
            self.assertEqual(second['liquid'],first['liquid'])
            self.assertEqual(second['rendered']['hits'],first['rendered']['hits']+1)
            self.assertEqual(second['rendered']['entries'],first['rendered']['entries'])
        self.assertEqual(cache_summary()['liquid']['entries'],2)
        self.assertNotEqual(render_globe('hp',120,.5,'50%').tobytes(),
                            render_globe('mp',120,.5,'50%').tobytes())
