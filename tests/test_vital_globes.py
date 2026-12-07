import unittest,tempfile
from pathlib import Path
from unittest.mock import Mock,patch
from vitals import display_value
from vital_globes import globe_rectangles,EMPTY,UNKNOWN,PALETTE
from hud_layout import clean,geometry,panel_config,save,load
from tracker import App

class GlobeTests(unittest.TestCase):
    def test_modes_keep_slots(self):
        for mode,exact,estimate,missing in [
            ('Value','58/187','—','—'),
            ('Percent','31%','~31%','—'),
            ('Both','58/187 - 31%','— - ~31%','— - —')]:
            self.assertEqual(display_value(.309,(58,187),mode),exact)
            self.assertEqual(display_value(.309,None,mode),estimate)
            self.assertEqual(display_value(None,None,mode),missing)
        self.assertEqual(display_value(1,(100,100)),'100/100 - 100%')
    def test_preferences_and_layout(self):
        c=clean(dict(enabled=['hp','mp','xp'],vital_style='Globes',vital_modes={'hp':'Both','mp':'Percent'},panel_rows={'vitals':'1'}))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json';save(c,p);self.assertEqual(load(p),c)
        g=geometry(panel_config(c,'vitals'),'HP / MP')
        self.assertEqual(g['orb_diameter'],84)
        self.assertEqual(len(g['cells']),2)
        self.assertGreater(g['cells'][1][2],g['cells'][0][2])
        for k,x,y,w,h in g['cells']:
            self.assertLessEqual(x+w,g['width'])
            self.assertLessEqual(y+h,g['height'])
        self.assertEqual(geometry(panel_config(c,'progression'),'XP / SP')['orb_diameter'],0)
        self.assertEqual(clean({'vital_style':'bad','vital_modes':{'hp':'bad'}})['vital_modes'],{'hp':'Both','mp':'Both'})
    def test_empty_full_partial_and_unknown(self):
        for k in ('hp','mp'):
            colors=lambda f:{r[-1] for r in globe_rectangles(k,84,f)}
            self.assertIn(UNKNOWN,colors(None));self.assertNotIn(UNKNOWN,colors(0))
            self.assertIn(EMPTY,colors(0));self.assertTrue(colors(0).isdisjoint(PALETTE[k]))
            self.assertTrue(colors(1).intersection(PALETTE[k]));self.assertNotIn(EMPTY,colors(1))
            self.assertIn(EMPTY,colors(.5));self.assertTrue(colors(.5).intersection(PALETTE[k]))
            for l,t,r,b,_ in globe_rectangles(k,84,.5):
                self.assertTrue(0<=l<r<=84 and 0<=t<b<=84)
    def test_globe_preview(self):
        a=App.__new__(App);a.hud_preview=Mock()
        a.hud_preview.winfo_width.return_value=900;a.hud_preview.cget.return_value='110'
        a.hud_opacity=92;a.hud_net_adena=False
        a.hud_config=clean(dict(enabled=['hp','mp'],vital_style='Globes',vital_modes={'hp':'Both','mp':'Percent'}))
        with patch('tracker.ImageTk.PhotoImage') as photo,patch('tracker.render_globe',wraps=__import__('ornate_globe').render_globe) as render:
            a.preview_hud()
        self.assertEqual(photo.call_count,2)
        self.assertEqual(a.hud_preview.create_image.call_count,2)
        self.assertEqual([c.args[3] for c in render.call_args_list],['449/505 - 89%','31%'])
        self.assertEqual(len(a.hud_preview_images),2)

    def test_coalesced_native_rectangles_are_pixel_identical_at_every_fill_step(self):
        import numpy as np
        from vital_globes import globe_paint_rectangles
        def raster(rects,d):
            pixels=np.zeros((d,d,3),np.uint8)
            for l,t,r,b,colour in rects:pixels[t:b,l:r]=colour
            return pixels
        reduced=0
        for kind in ('hp','mp'):
            for d in (12,63,84,120,240):
                for fraction in (None,*(i/100 for i in range(101))):
                    old=globe_rectangles(kind,d,fraction)
                    new=globe_paint_rectangles(kind,d,fraction)
                    np.testing.assert_array_equal(raster(old,d),raster(new,d))
                    self.assertLessEqual(len(new),len(old))
                    reduced+=len(old)-len(new)
        self.assertGreater(reduced,0)

    def test_live_globe_paint_cache_is_independent_and_bounded(self):
        from vital_globes import _rectangles,_paint_rectangles,globe_paint_rectangles
        _rectangles.cache_clear();_paint_rectangles.cache_clear()
        self.addCleanup(_rectangles.cache_clear)
        self.addCleanup(_paint_rectangles.cache_clear)
        a=globe_paint_rectangles('hp',84,.31)
        self.assertIs(a,globe_paint_rectangles('hp',84,.31))
        self.assertEqual(_paint_rectangles.cache_info().hits,1)
        self.assertEqual(_rectangles.cache_info().currsize,0)
        for d in (84,120):
            for i in range(101):globe_paint_rectangles('hp',d,i/100)
        self.assertEqual(_paint_rectangles.cache_info().currsize,128)
        self.assertEqual(_rectangles.cache_info().currsize,0)

    def test_circle_geometry_exact_legacy_scanlines_and_bounded_reuse(self):
        from math import sqrt
        from vital_globes import _circle_geometry,_scanlines,RIM,SURFACE
        def original(kind,d,steps):
            if d<12:return ()
            out=[];center=d/2;radius=center-1;inner=radius-3
            level=d-4 if steps==0 else 4 if steps==100 else d-4-round((d-8)*(steps or 0)/100)
            for y in range(d):
                dy=y+.5-center
                if abs(dy)>=radius:continue
                extent=sqrt(radius*radius-dy*dy)
                left=max(0,round(center-extent));right=min(d,round(center+extent))
                out.append((left,y,right,y+1,RIM))
                if abs(dy)>=inner:continue
                extent=sqrt(inner*inner-dy*dy)
                l=round(center-extent);r=round(center+extent)
                if steps is None:colour=UNKNOWN
                elif steps==0 or y<level:colour=EMPTY
                elif y==level and steps<100:colour=SURFACE[kind]
                else:colour=PALETTE[kind][max(0,min(3,3-int(4*y/d)))]
                if r>l:out.append((l,y,r,y+1,colour))
            return tuple(out)
        _circle_geometry.cache_clear()
        self.addCleanup(_circle_geometry.cache_clear)
        for d in (11,12,63,84,120,240):
            for kind in ('hp','mp'):
                for steps in (None,*range(101)):
                    self.assertEqual(_scanlines(kind,d,steps),original(kind,d,steps))
        info=_circle_geometry.cache_info()
        self.assertEqual(info.misses,5)
        self.assertEqual(info.hits,5*203)
        self.assertEqual(info.currsize,3)
