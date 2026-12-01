"""Bounded fit decisions and transactional base-font reuse, no cached GDI handles."""
import ctypes as c
from ctypes import wintypes as w
import unittest
from unittest.mock import Mock,patch
from hud import Hud,TEXT_FIT_LIMIT


class HudTextFitTests(unittest.TestCase):
    def panel(self):
        h=Hud.__new__(Hud)
        h.g=Mock();h.u=Mock();h.font=Mock(return_value=2);h.text=Mock()
        h.g.SelectObject.return_value=99
        def measure(dc,string,count,rect,flags):
            r=c.cast(rect,c.POINTER(w.RECT)).contents
            r.right=90 if h.g.SelectObject.call_args.args[1]==1 else 48
            return 10
        h.u.DrawTextW.side_effect=measure
        return h

    def fit(self,h,text='~99,999',width=51,font=1,size=17,weight=600,center=False):
        h.fitted_text(3,text,(0,0,width,24),font,(255,255,255),size,weight,center=center)

    def test_repeated_reduced_text_skips_measurement_but_releases_font(self):
        h=self.panel()
        self.fit(h);self.assertEqual(h.u.DrawTextW.call_count,2)
        self.fit(h,center=True)
        self.assertEqual(h.u.DrawTextW.call_count,2)
        self.assertEqual(h.g.DeleteObject.call_count,2)
        h.text.assert_called_with(3,'~99,999',(0,0,51,24),2,(255,255,255),center=True)
        self.assertEqual(len(h._text_fit),1)
        # Changing the available width, font or text must miss.
        self.fit(h,width=55);self.fit(h,text='different');self.fit(h,weight=400)
        self.assertEqual(h.u.DrawTextW.call_count,8)

    def test_base_font_fit_and_bounded_lru(self):
        h=self.panel()
        self.fit(h,width=100);self.fit(h,width=100)
        self.assertEqual(h.u.DrawTextW.call_count,1)
        h.font.assert_not_called()
        for i in range(TEXT_FIT_LIMIT):self.fit(h,text=str(i),width=100)
        self.assertEqual(len(h._text_fit),TEXT_FIT_LIMIT)
        self.assertNotIn(('~99,999',100,1,17,600),h._text_fit)
        h.clear_text_fit()
        self.fit(h,width=100)
        self.assertEqual(len(h._text_fit),1)

    def test_failed_measurement_or_font_creation_does_not_cache(self):
        h=self.panel()
        h.u.DrawTextW.side_effect=None;h.u.DrawTextW.return_value=0
        self.fit(h);self.assertFalse(h._text_fit)
        h=self.panel();h.font.return_value=None
        self.fit(h);self.assertFalse(h._text_fit)
        h=self.panel();self.fit(h)
        h.font.return_value=None
        self.fit(h);self.assertFalse(h._text_fit)

    def test_temporary_font_released_on_cached_draw_exception(self):
        h=self.panel();self.fit(h)
        h.text.side_effect=RuntimeError('draw')
        with self.assertRaisesRegex(RuntimeError,'draw'):self.fit(h)
        self.assertEqual(h.g.DeleteObject.call_count,2)

    def test_display_messages_clear_fit(self):
        h=self.panel()
        for msg in (0x1A,0x1D,0x7E,0x2E0):
            self.fit(h,width=100)
            self.assertTrue(h._text_fit)
            h.wndproc(1,msg,0,0)
            self.assertFalse(h._text_fit)
            h.u.DefWindowProcW.assert_called_with(1,msg,0,0)

    def test_text_restores_selected_font_on_exception(self):
        h=self.panel()
        h.text=Hud.text.__get__(h,Hud)
        h.u.DrawTextW.side_effect=RuntimeError('draw')
        with self.assertRaisesRegex(RuntimeError,'draw'):
            h.text(3,'x',(0,0,10,20),1,(255,255,255))
        h.g.SelectObject.assert_called_with(3,99)

    def test_layout_reuses_fonts_and_failed_replacement_is_transactional(self):
        h=self.panel();h.hwnd=1;h.shown=False;h.small=10;h.large=11
        h.finish_drag=Mock()
        h.layout=dict(small=14,large=19,width=100,height=50,title='old')
        self.fit(h,width=100)
        same=dict(h.layout,title='new')
        with patch('hud.layout_geometry',return_value=same):h.configure_layout({},'new')
        h.font.assert_not_called();h.g.DeleteObject.assert_not_called()
        self.assertEqual((h.small,h.large),(10,11));self.assertFalse(h._text_fit)
        larger=dict(same,small=16,large=21)
        h.font.side_effect=[20,None]
        with patch('hud.layout_geometry',return_value=larger):
            with self.assertRaisesRegex(RuntimeError,'HUD fonts'):h.configure_layout({},'new')
        self.assertEqual((h.small,h.large),(10,11));self.assertEqual(h.layout,same)
        h.g.DeleteObject.assert_called_once_with(20)
        h.font.side_effect=[21,22];h.g.DeleteObject.reset_mock()
        with patch('hud.layout_geometry',return_value=larger):h.configure_layout({},'new')
        self.assertEqual((h.small,h.large),(21,22))
        self.assertEqual([x.args[0] for x in h.g.DeleteObject.call_args_list],[10,11])
