"""Owned HUD paint surfaces: reuse allocations, not stale pixels."""
import ctypes as c
import unittest
from unittest.mock import Mock, call, patch
from hud import Hud


class PaintBufferTests(unittest.TestCase):
    def panel(self):
        h=Hud.__new__(Hud)
        h.g=Mock();h.u=Mock()
        h.dimensions=Mock(return_value=(100,50))
        h.paint_layout=Mock()
        h.g.CreateCompatibleDC.return_value=20
        h.g.CreateCompatibleBitmap.return_value=30
        h.g.SelectObject.side_effect=lambda dc,obj: 40 if obj==30 else 30
        h.g.BitBlt.return_value=True
        return h

    def test_reuses_one_allocation_but_repaints_every_time(self):
        h=self.panel()
        for _ in range(12):h.paint_buffered(1)
        h.g.CreateCompatibleDC.assert_called_once_with(1)
        h.g.CreateCompatibleBitmap.assert_called_once_with(1,100,50)
        self.assertEqual(h.paint_layout.call_args_list,[call(20)]*12)
        self.assertEqual(h.g.BitBlt.call_count,12)
        self.assertEqual(h.g.SelectObject.call_args_list,[call(20,30),call(20,40)]*12)
        h.g.DeleteObject.assert_not_called()
        h.release_paint_buffer();h.release_paint_buffer()
        h.g.DeleteDC.assert_called_once_with(20)
        h.g.DeleteObject.assert_called_once_with(30)
        self.assertIsNone(h._paint_buffer)

    def test_resize_discards_old_surface_before_allocating_new(self):
        h=self.panel();h.paint_buffered(1)
        h.dimensions.return_value=(200,80)
        h.g.CreateCompatibleDC.return_value=21
        h.g.CreateCompatibleBitmap.return_value=31
        h.g.SelectObject.side_effect=lambda dc,obj:40 if obj==31 else 31
        h.paint_buffered(1)
        h.g.DeleteDC.assert_called_once_with(20)
        h.g.DeleteObject.assert_called_once_with(30)
        h.g.CreateCompatibleBitmap.assert_called_with(1,200,80)
        h.release_paint_buffer()
        self.assertEqual(h.g.DeleteDC.call_args_list,[call(20),call(21)])
        self.assertEqual(h.g.DeleteObject.call_args_list,[call(30),call(31)])

    def test_allocation_failure_draws_directly_and_retries_next_time(self):
        for fail in ('CreateCompatibleDC','CreateCompatibleBitmap'):
            with self.subTest(fail=fail):
                h=self.panel()
                getattr(h.g,fail).return_value=None
                h.paint_buffered(1)
                h.paint_layout.assert_called_once_with(1)
                h.g.BitBlt.assert_not_called()
                h.g.DeleteObject.assert_not_called()
                if fail=='CreateCompatibleBitmap':h.g.DeleteDC.assert_called_once_with(20)
                else:h.g.DeleteDC.assert_not_called()
                self.assertIsNone(getattr(h,'_paint_buffer',None))
                getattr(h.g,fail).return_value=20 if fail=='CreateCompatibleDC' else 30
                h.paint_buffered(1)
                h.paint_layout.assert_called_with(20)

    def test_invalid_selection_blit_or_restore_releases_and_falls_back(self):
        for failure in ('select','blit','restore'):
            with self.subTest(failure=failure):
                h=self.panel()
                if failure=='select':h.g.SelectObject.side_effect=None;h.g.SelectObject.return_value=c.c_void_p(-1).value
                elif failure=='restore':h.g.SelectObject.side_effect=[40,0]
                else:h.g.BitBlt.return_value=False
                h.paint_buffered(1)
                h.paint_layout.assert_called_with(1)
                h.g.DeleteDC.assert_called_once_with(20)
                h.g.DeleteObject.assert_called_once_with(30)
                self.assertLess(h.g.mock_calls.index(call.DeleteDC(20)),h.g.mock_calls.index(call.DeleteObject(30)))
                self.assertIsNone(h._paint_buffer)

    def test_render_exception_restores_selection_and_releases(self):
        h=self.panel()
        h.paint_layout.side_effect=RuntimeError('paint')
        with self.assertRaisesRegex(RuntimeError,'paint'):h.paint_buffered(1)
        h.g.SelectObject.assert_called_with(20,40)
        h.g.DeleteDC.assert_called_once_with(20)
        h.g.DeleteObject.assert_called_once_with(30)
        self.assertIsNone(h._paint_buffer)

    def test_hide_and_display_change_release_surface(self):
        h=self.panel();h.hwnd=1;h.shown=True
        h.release_press=Mock();h.set_interactive=Mock()
        h.paint_buffered(1)
        h.hide();h.hide()
        self.assertFalse(h.shown)
        h.g.DeleteDC.assert_called_once_with(20)
        h.g.DeleteObject.assert_called_once_with(30)
        h.paint_buffered(1)
        h.wndproc(1,0x7E,0,0)
        self.assertEqual(h.g.DeleteDC.call_count,2)
        self.assertEqual(h.g.DeleteObject.call_count,2)

    def test_close_releases_buffer_before_destroying_window(self):
        h=self.panel();h.hwnd=1;h.name='hud';h.instance=2
        h.cancel_placement=Mock();h.finish_drag=Mock()
        h.brush=h.divider=h.small=h.large=h.control=h.lock_brush=None
        h.paint_buffered(1)
        def destroy(hwnd):
            self.assertIsNone(h._paint_buffer)
            h.g.DeleteDC.assert_called_once_with(20)
            return True
        h.u.DestroyWindow.side_effect=destroy
        h.close()
        h.g.DeleteObject.assert_called_once_with(30)
        self.assertIsNone(h.hwnd)


    def test_paint_and_allocation_timings_distinguish_reuse(self):
        from performance_stats import PerformanceStats
        h=self.panel();stats=PerformanceStats()
        with patch('hud.performance',stats):
            for _ in range(12):h.paint_buffered(1)
            h.release_paint_buffer()
            h.paint_buffered(1)
            h.paint_layout.side_effect=RuntimeError('paint')
            with self.assertRaises(RuntimeError):h.paint_buffered(1)
        ops=stats.report()['operations']
        self.assertEqual(ops['hud_paint']['calls'],14)
        self.assertEqual(ops['hud_paint']['errors'],1)
        self.assertEqual(ops['hud_buffer_alloc']['calls'],2)

    def test_failed_dc_release_preserves_selected_bitmap_and_blocks_reallocation(self):
        h=self.panel();h.paint_buffered(1)
        h.g.DeleteDC.return_value=False
        self.assertFalse(h.release_paint_buffer())
        self.assertEqual(h._paint_buffer,(None,20,30))
        h.g.DeleteObject.assert_not_called()
        h.paint_buffered(1)
        h.paint_layout.assert_called_with(1)
        h.g.CreateCompatibleDC.assert_called_once()
        h.g.DeleteObject.assert_not_called()
        h.g.DeleteDC.return_value=True
        self.assertTrue(h.release_paint_buffer())
        h.g.DeleteObject.assert_called_once_with(30)
        self.assertIsNone(h._paint_buffer)

    def test_failed_bitmap_release_retries_only_bitmap(self):
        h=self.panel();h.paint_buffered(1)
        h.g.DeleteObject.side_effect=[False,True]
        self.assertFalse(h.release_paint_buffer())
        self.assertEqual(h._paint_buffer,(None,None,30))
        self.assertTrue(h.release_paint_buffer())
        h.g.DeleteDC.assert_called_once_with(20)
        self.assertEqual(h.g.DeleteObject.call_args_list,[call(30),call(30)])

    def test_failed_allocation_cleanup_retains_dc_without_allocating_more(self):
        h=self.panel()
        h.g.CreateCompatibleBitmap.return_value=None
        h.g.DeleteDC.return_value=False
        h.paint_buffered(1)
        self.assertEqual(h._paint_buffer,(None,20,None))
        h.paint_buffered(1)
        h.g.CreateCompatibleDC.assert_called_once()
        h.g.DeleteDC.return_value=True
        self.assertTrue(h.release_paint_buffer())

    def test_failed_surface_release_does_not_prevent_window_close(self):
        h=self.panel();h.hwnd=1;h.name='hud';h.instance=2
        h.cancel_placement=Mock();h.finish_drag=Mock()
        h.paint_buffered(1)
        h.g.DeleteDC.side_effect=[OSError('native fault'),True]
        with self.assertRaisesRegex(RuntimeError,'paint surface'):h.close()
        h.u.DestroyWindow.assert_called_once_with(1)
        self.assertIsNone(h.hwnd)
        self.assertEqual(h._paint_buffer,(None,20,30))
        h.g.DeleteObject.assert_not_called()
        h.close()
        h.u.DestroyWindow.assert_called_once_with(1)
        h.g.DeleteObject.assert_called_once_with(30)
        self.assertIsNone(h._paint_buffer)

    def test_hide_attempts_native_window_even_after_input_cleanup_failures(self):
        for failing in ('release_press','set_interactive'):
            h=self.panel();h.hwnd=1;h.shown=True;h.position=(4,5)
            h.release_press=Mock();h.set_interactive=Mock()
            getattr(h,failing).side_effect=RuntimeError('input cleanup fault')
            with self.assertRaisesRegex(RuntimeError,'input cleanup fault'):h.hide()
            h.release_press.assert_called_once()
            h.set_interactive.assert_called_once_with(False)
            h.u.ShowWindow.assert_called_once_with(1,0)
            self.assertFalse(h.shown)
            self.assertIsNone(h.position)
