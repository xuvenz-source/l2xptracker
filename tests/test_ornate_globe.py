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


    def test_retirement_during_native_upload_restores_selection_before_release(self):
        for reuse in (False,True):
            with self.subTest(reuse=reuse):
                u,g=Mock(),Mock()
                g.CreateCompatibleDC.return_value=10
                g.SelectObject.return_value=30
                memory=c.create_string_buffer(16)
                def dib(dc,header,usage,data,section,offset):
                    c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory);return 20
                g.CreateDIBSection.side_effect=dib
                surface=LayeredSurface(g)
                im=Image.new('RGBA',(2,2))
                if reuse:surface.present(u,3,im,100)
                g.reset_mock()
                def interrupted(*args):
                    self.assertFalse(surface.release())
                    self.assertFalse(surface.release())
                    self.assertFalse(surface.ready)
                    g.DeleteDC.assert_not_called();g.DeleteObject.assert_not_called()
                    with self.assertRaises(RuntimeError):surface.present(u,3,im,80)
                    self.assertFalse(surface.present_existing(u,3,80))
                    return True
                u.UpdateLayeredWindow.side_effect=interrupted
                if reuse:self.assertFalse(surface.present_existing(u,3,80))
                else:surface.present(u,3,im,80)
                self.assertIsNone(surface.buffer)
                self.assertFalse(surface.ready)
                self.assertEqual(g.mock_calls[-3:],[
                    unittest.mock.call.SelectObject(10,30),
                    unittest.mock.call.DeleteDC(10),unittest.mock.call.DeleteObject(20)])
                u.UpdateLayeredWindow.side_effect=None
                surface.present(u,3,im,80)
                self.assertTrue(surface.ready)
                surface.release()

    def test_deferred_release_failure_retains_owner_for_retry(self):
        u,g=Mock(),Mock();g.CreateCompatibleDC.return_value=10;g.SelectObject.return_value=30
        memory=c.create_string_buffer(16)
        def dib(dc,header,usage,data,section,offset):
            c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory);return 20
        g.CreateDIBSection.side_effect=dib
        g.DeleteDC.return_value=False
        surface=LayeredSurface(g)
        def interrupted(*args):
            surface.release()
            return True
        u.UpdateLayeredWindow.side_effect=interrupted
        surface.present(u,3,Image.new('RGBA',(2,2)),100)
        self.assertFalse(surface.ready)
        self.assertEqual(surface.buffer,(None,10,20,None))
        g.DeleteObject.assert_not_called()
        g.DeleteDC.return_value=True
        self.assertTrue(surface.release())
        self.assertIsNone(surface.buffer)
        g.DeleteObject.assert_called_once_with(20)

    def test_hidden_globe_does_not_republish_after_interrupted_alpha_upload(self):
        for destroy in (False,True):
            with self.subTest(destroy=destroy):
                h=GlobeHud.__new__(GlobeHud);h.layout=geometry({},'HP GLOBE')
                h.widget_values={'hp':('HP','89%'),'hp_fill':.89};h.opacity=92;h.surface_key=None
                h.u=Mock();h.g=Mock();h.hwnd=3;h.shown=True
                h.alpha_surface=Mock()
                with patch('globe_hud.present') as show:
                    h.present_surface();h.opacity=80
                    def interrupted(*args):
                        if destroy:h.hwnd=None
                        else:h.shown=False
                        return False
                    h.alpha_surface.present_existing.side_effect=interrupted
                    h.present_surface()
                    show.assert_called_once()
                    self.assertIsNone(h.surface_key)

    def test_opacity_only_republishes_native_bitmap_without_upload(self):
        u,g=Mock(),Mock()
        g.CreateCompatibleDC.return_value=10
        g.SelectObject.return_value=30
        memory=c.create_string_buffer(32)
        def dib(dc,header,usage,data,section,offset):
            c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory);return 20
        g.CreateDIBSection.side_effect=dib
        u.UpdateLayeredWindow.return_value=True
        surface=LayeredSurface(g)
        self.addCleanup(surface.release)
        im=Image.new('RGBA',(2,2),(200,100,50,128))
        self.assertFalse(surface.present_existing(u,3,80))
        surface.allocate(im.size)
        self.assertFalse(surface.present_existing(u,3,80))
        with patch('layered_globe.premultiplied_bgra',wraps=premultiplied_bgra) as convert:
            surface.present(u,3,im,92)
            first=memory.raw
            self.assertTrue(surface.present_existing(u,3,80))
            self.assertEqual(memory.raw,first)
            convert.assert_called_once_with(im)
            self.assertEqual(u.UpdateLayeredWindow.call_count,2)
            args=u.UpdateLayeredWindow.call_args.args
            self.assertEqual(c.cast(args[-2],c.POINTER(Blend)).contents.alpha,204)
            # Normal presentation still uploads even if the same PIL object
            # was edited in place; this optimization is not an identity cache.
            im.putpixel((0,0),(255,100,20,255))
            surface.present(u,3,im,80)
            self.assertEqual(memory.raw[:4],bytes((20,100,255,255)))
            self.assertEqual(convert.call_count,2)
        surface.release()
        self.assertFalse(surface.present_existing(u,3,80))

    def test_opacity_reuse_failure_releases_surface_and_requires_fresh_upload(self):
        u,g=Mock(),Mock()
        g.CreateCompatibleDC.return_value=10
        g.SelectObject.return_value=30
        memory=c.create_string_buffer(16)
        def dib(dc,header,usage,data,section,offset):
            c.cast(data,c.POINTER(c.c_void_p))[0]=c.addressof(memory);return 20
        g.CreateDIBSection.side_effect=dib
        u.UpdateLayeredWindow.return_value=True
        surface=LayeredSurface(g)
        self.addCleanup(surface.release)
        im=Image.new('RGBA',(2,2))
        surface.present(u,3,im,92)
        u.UpdateLayeredWindow.return_value=False
        with self.assertRaises(RuntimeError):surface.present_existing(u,3,80)
        self.assertIsNone(surface.buffer)
        self.assertFalse(surface.present_existing(u,3,92))
        u.UpdateLayeredWindow.return_value=True
        surface.present(u,3,im,92)
        self.assertTrue(surface.present_existing(u,3,80))
        self.assertEqual(g.CreateDIBSection.call_count,2)

    def test_globe_only_reuses_surface_for_opacity_and_retries_failed_update(self):
        h=GlobeHud.__new__(GlobeHud);h.layout=geometry({},'HP GLOBE')
        h.widget_values={'hp':('HP','89%'),'hp_fill':.89}
        h.opacity=92;h.surface_key=None;h.editing=False
        h.u=Mock();h.g=Mock();h.hwnd=3
        h.alpha_surface=Mock()
        h.alpha_surface.present_existing.return_value=True
        with patch('globe_hud.render_globe',return_value=Image.new('RGBA',(80,80))) as render,patch('globe_hud.present') as show:
            h.present_surface()
            h.opacity=80;h.present_surface()
            render.assert_called_once();show.assert_called_once()
            h.alpha_surface.present_existing.assert_called_once_with(h.u,h.hwnd,80)
            h.widget_values['hp']=('HP','88%')
            h.present_surface()
            self.assertEqual(show.call_count,2)
            h.widget_values['hp_fill']=.88
            h.present_surface()
            self.assertEqual(show.call_count,3)
            h.editing=True;h.present_surface()
            self.assertEqual(show.call_count,4)
            h.layout=geometry({'globe_sizes':{'hp':160}},'HP GLOBE')
            self.assertEqual(h.layout['orb_diameter'],160)
            h.present_surface()
            self.assertEqual(show.call_count,5)
            h.alpha_surface.present_existing.return_value=False
            h.opacity=85;h.present_surface()
            self.assertEqual(show.call_count,6)
            h.alpha_surface.present_existing.side_effect=RuntimeError('native failure')
            h.opacity=90
            with self.assertRaises(RuntimeError):h.present_surface()
            self.assertIsNone(h.surface_key)
            # Return to the previously successful opacity: cannot be skipped.
            h.opacity=85;h.present_surface()
            self.assertEqual(show.call_count,7)

    def test_static_move_toolbar_pixel_parity_and_cache_isolation(self):
        from PIL import ImageDraw
        from ornate_globe import with_move_bar,_move_bar_layer,MOVE_BAR_HEIGHT,font_at
        def original(image,kind):
            w,h=image.size
            canvas=Image.new('RGBA',(w,h+MOVE_BAR_HEIGHT))
            canvas.paste(image,(0,MOVE_BAR_HEIGHT))
            draw=ImageDraw.Draw(canvas)
            draw.rounded_rectangle((0,0,w-1,MOVE_BAR_HEIGHT-3),radius=4,fill=(25,24,28,255),outline=(154,132,89,255))
            draw.line((w-26,3,w-26,MOVE_BAR_HEIGHT-6),fill=(105,88,59,255))
            for y in (7,11,15):
                draw.line((5,y,10,y),fill=(183,161,119,255),width=1)
            draw.text((14,12),kind.upper() if w<105 else kind.upper()+' MOVE',font=font_at(9 if w<105 else 11),fill=(237,218,180,255),anchor='lm')
            x=w-13
            draw.arc((x-4,4,x+4,14),180,360,fill=(228,197,139,255),width=2)
            draw.rounded_rectangle((x-6,11,x+6,19),radius=2,fill=(228,197,139,255))
            draw.line((x,14,x,17),fill=(39,32,23,255),width=2)
            return canvas
        _move_bar_layer.cache_clear()
        self.addCleanup(_move_bar_layer.cache_clear)
        for kind in ('hp','mp'):
            for d in (80,104,105,120,240):
                for colour in ((200,30,10,128),(30,10,200,255)):
                    im=Image.new('RGBA',(d,d),colour)
                    expected=original(im,kind)
                    actual=with_move_bar(im,kind)
                    self.assertEqual(actual.tobytes(),expected.tobytes())
                    actual.putpixel((14,12),(0,0,0,0))
                    self.assertEqual(with_move_bar(im,kind).tobytes(),expected.tobytes())
                    self.assertEqual(im.getpixel((0,0)),colour)
        info=_move_bar_layer.cache_info()
        self.assertEqual(info.misses,10)
        self.assertEqual(info.hits,30)
        self.assertEqual(info.currsize,4)

    def test_retired_alpha_dc_blocks_new_allocations_until_released(self):
        g=Mock();surface=LayeredSurface(g)
        surface.buffer=((80,80),10,20,c.c_void_p(100));surface.ready=True
        g.DeleteDC.return_value=False
        self.assertFalse(surface.release())
        self.assertEqual(surface.buffer,(None,10,20,None))
        self.assertFalse(surface.ready)
        self.assertFalse(surface.present_existing(Mock(),3,80))
        with self.assertRaisesRegex(RuntimeError,'previous globe surface'):surface.allocate((80,80))
        g.CreateCompatibleDC.assert_not_called()
        g.DeleteObject.assert_not_called()
        g.DeleteDC.return_value=True
        self.assertTrue(surface.release())
        g.DeleteObject.assert_called_once_with(20)
        self.assertIsNone(surface.buffer)

    def test_retired_alpha_bitmap_retries_without_deleting_dc_twice(self):
        g=Mock();surface=LayeredSurface(g)
        surface.buffer=((80,80),10,20,c.c_void_p(100))
        g.DeleteObject.side_effect=[False,True]
        self.assertFalse(surface.release())
        self.assertEqual(surface.buffer,(None,None,20,None))
        self.assertTrue(surface.release())
        g.DeleteDC.assert_called_once_with(10)
        self.assertEqual(g.DeleteObject.call_count,2)

    def test_alpha_allocation_failure_preserves_unreleased_dc(self):
        g=Mock();surface=LayeredSurface(g)
        g.CreateCompatibleDC.return_value=10
        g.CreateDIBSection.return_value=0
        g.DeleteDC.return_value=False
        with self.assertRaisesRegex(RuntimeError,'alpha bitmap'):surface.allocate((80,80))
        self.assertEqual(surface.buffer,(None,10,0,None))
        with self.assertRaisesRegex(RuntimeError,'previous globe surface'):surface.allocate((80,80))
        g.CreateCompatibleDC.assert_called_once()
        g.DeleteDC.return_value=True
        self.assertTrue(surface.release())
        g.DeleteObject.assert_not_called()

    def test_globe_close_reports_failed_alpha_cleanup_after_base_close(self):
        h=GlobeHud.__new__(GlobeHud);h.alpha_surface=LayeredSurface(Mock())
        h.alpha_surface.buffer=((80,80),10,20,c.c_void_p(100))
        h.alpha_surface.gdi.DeleteDC.side_effect=[False,True]
        with patch('hud.Hud.close') as close:
            with self.assertRaisesRegex(RuntimeError,'alpha surface'):h.close()
            close.assert_called_once()
            self.assertIsNotNone(h.alpha_surface.buffer)
            h.close()
            self.assertEqual(close.call_count,2)
        self.assertIsNone(h.alpha_surface.buffer)

    def test_globe_scanlines_preserve_original_precision_and_pixels(self):
        from ornate_globe import art_layers,liquid_scanlines,liquid_layer
        def original(d):
            x,y,*_=art_layers(d)
            depth=np.clip((y[:,0]+.784)/1.568,0,1)**1.4
            horizontal=((x[0]+.28)/.40)**2
            gradients=[]
            for top,bottom in (((173,24,31),(65,8,16)),((25,88,179),(5,19,68))):
                top=np.array(top);bottom=np.array(bottom)
                gradients.append(top+(bottom-top)*depth[:,None])
            return horizontal,*gradients
        liquid_scanlines.cache_clear();liquid_layer.cache_clear()
        self.addCleanup(liquid_scanlines.cache_clear)
        self.addCleanup(liquid_layer.cache_clear)
        for d in (80,120,240):
            static=liquid_scanlines(d)
            for actual,expected in zip(static,original(d)):
                np.testing.assert_array_equal(actual,expected)
                self.assertEqual(actual.dtype,expected.dtype)
                self.assertFalse(actual.flags.writeable)
            for kind in ('hp','mp'):
                for steps in (1,37,99,100):
                    liquid_layer.cache_clear()
                    with patch('ornate_globe.liquid_scanlines',side_effect=original):
                        expected=liquid_layer(kind,d,steps).tobytes()
                    liquid_layer.cache_clear()
                    self.assertEqual(liquid_layer(kind,d,steps).tobytes(),expected)
        info=liquid_scanlines.cache_info()
        self.assertEqual(info.misses,3)
        self.assertEqual(info.hits,24)
        self.assertEqual(info.currsize,3)
        liquid_scanlines(81)
        self.assertEqual(liquid_scanlines.cache_info().currsize,3)
        self.assertLessEqual(sum(x.nbytes for x in liquid_scanlines(240)),50000)

    def test_wave_scanline_cache_preserves_exact_pixels_and_precision(self):
        from ornate_globe import art_layers,liquid_layer,liquid_wave_scanline
        def original(d):
            x,*_=art_layers(d)
            return .045*np.sin((x[0]+.15)*3.8)
        liquid_wave_scanline.cache_clear();liquid_layer.cache_clear()
        self.addCleanup(liquid_wave_scanline.cache_clear)
        self.addCleanup(liquid_layer.cache_clear)
        for d in (80,121,240):
            wave=liquid_wave_scanline(d)
            np.testing.assert_array_equal(wave,original(d))
            self.assertEqual(wave.dtype,original(d).dtype)
            self.assertFalse(wave.flags.writeable)
            for kind in ('hp','mp'):
                for steps in (0,1,9,50,91,99,100,None):
                    liquid_layer.cache_clear()
                    with patch('ornate_globe.liquid_wave_scanline',side_effect=original):
                        expected=liquid_layer(kind,d,steps).tobytes()
                    liquid_layer.cache_clear()
                    self.assertEqual(liquid_layer(kind,d,steps).tobytes(),expected)
        info=liquid_wave_scanline.cache_info()
        self.assertEqual(info.misses,3)
        self.assertEqual(info.hits,30)
        self.assertEqual(info.currsize,3)
        self.assertLessEqual(liquid_wave_scanline(240).nbytes,2880)
        liquid_wave_scanline(81)
        self.assertEqual(liquid_wave_scanline.cache_info().currsize,3)

    def test_retired_surface_does_not_latch_successful_globe_key(self):
        h=GlobeHud.__new__(GlobeHud);h.layout=geometry({},'HP GLOBE')
        h.widget_values={'hp':('HP','89%'),'hp_fill':.89};h.opacity=92
        h.surface_key=None;h.editing=False;h.u=Mock();h.g=Mock();h.hwnd=3
        h.alpha_surface=Mock(ready=False)
        h.alpha_surface.present_existing.return_value=False
        def upload(*args,**kwargs):
            h.alpha_surface.ready=False
        with patch('globe_hud.render_globe',return_value=Image.new('RGBA',(80,80))),patch(
                'globe_hud.present',side_effect=upload) as show:
            h.present_surface()
            self.assertIsNone(h.surface_key)
            h.present_surface()
            self.assertEqual(show.call_count,2)
            show.side_effect=lambda *a,**kw:setattr(h.alpha_surface,'ready',True)
            h.present_surface();h.present_surface()
            self.assertIsNotNone(h.surface_key)
            self.assertEqual(show.call_count,3)
            # A retirement between calls cannot leave identical content
            # permanently skipped, even if the key was not cleared.
            h.alpha_surface.ready=False
            h.present_surface()
            self.assertEqual(show.call_count,4)
            h.present_surface()
            self.assertEqual(show.call_count,4)
