"""Owned native HUD handles are released once, including partial setup."""
import unittest
from unittest.mock import Mock,call
from hud import Hud


class HudResourceLifecycleTests(unittest.TestCase):
    def fake_hud(self):
        h=Hud.__new__(Hud)
        h.u=Mock();h.g=Mock()
        h.hwnd=None;h.shown=False;h.position=None
        h.name='test';h.instance=10;h._class_registered=True;h._closing=False
        h.placement=None;h.drag=None
        for name in Hud.OWNED_OBJECTS:setattr(h,name,None)
        h.font=Mock(side_effect=[103,104])
        h.g.CreateSolidBrush.side_effect=[101,102,105,106]
        return h

    def test_partial_base_creation_unwinds_only_owned_handles(self):
        for index in range(6):
            h=self.fake_hud()
            handles=iter(range(101,107))
            def allocate(*args):
                handle=next(handles)
                return None if handle==101+index else handle
            h.font.side_effect=allocate
            h.g.CreateSolidBrush.side_effect=allocate
            with self.assertRaisesRegex(RuntimeError,'Could not create HUD'):
                h.create_base_objects()
            h.close();h.close()
            self.assertEqual(h.g.DeleteObject.call_args_list,[call(n) for n in range(101,101+index)])
            h.u.UnregisterClassW.assert_called_once_with('test',10)
            h.u.DestroyWindow.assert_not_called()

    def test_successful_close_is_idempotent(self):
        h=self.fake_hud();h.create_base_objects()
        h.hwnd=50;h.shown=True;h.position=(1,2)
        h.close();h.close()
        h.u.DestroyWindow.assert_called_once_with(50)
        h.u.UnregisterClassW.assert_called_once_with('test',10)
        self.assertEqual(h.g.DeleteObject.call_args_list,[call(n) for n in range(101,107)])
        self.assertIsNone(h.hwnd)
        self.assertFalse(h.shown)
        self.assertIsNone(h.position)
        self.assertTrue(all(getattr(h,name) is None for name in Hud.OWNED_OBJECTS))

    def test_failed_destroy_keeps_native_handles_until_retry(self):
        h=self.fake_hud();h.create_base_objects();h.hwnd=50
        h.u.DestroyWindow.side_effect=[False,True]
        with self.assertRaisesRegex(RuntimeError,'destroy HUD'):
            h.close()
        self.assertEqual(h.hwnd,50)
        h.g.DeleteObject.assert_not_called()
        h.u.UnregisterClassW.assert_not_called()
        self.assertFalse(h._closing)
        h.close()
        self.assertEqual(h.u.DestroyWindow.call_count,2)
        self.assertEqual(h.g.DeleteObject.call_count,6)

    def test_failed_release_retries_only_remaining_ownership(self):
        h=self.fake_hud();h.create_base_objects()
        h.g.DeleteObject.side_effect=lambda handle:handle!=103
        h.u.UnregisterClassW.side_effect=[False,True]
        with self.assertRaisesRegex(RuntimeError,'small, window class'):h.close()
        self.assertEqual(h.small,103)
        self.assertTrue(h._class_registered)
        h.g.DeleteObject.side_effect=None
        h.close();h.close()
        self.assertEqual(h.g.DeleteObject.call_args_list,[call(n) for n in range(101,107)]+[call(103)])
        self.assertEqual(h.u.UnregisterClassW.call_count,2)

    def test_raised_object_release_does_not_prevent_remaining_cleanup(self):
        h=self.fake_hud();h.create_base_objects()
        def release(handle):
            if handle==102:raise OSError('native error')
            return True
        h.g.DeleteObject.side_effect=release
        with self.assertRaisesRegex(RuntimeError,'divider'):h.close()
        self.assertEqual(h.g.DeleteObject.call_count,6)
        h.u.UnregisterClassW.assert_called_once()
        self.assertEqual(h.divider,102)
        self.assertIsNone(h.brush)
        self.assertIsNone(h.lock_brush)
        h.g.DeleteObject.side_effect=None
        h.close()
        self.assertEqual(h.g.DeleteObject.call_args_list[-1],call(102))
        self.assertEqual(h.g.DeleteObject.call_count,7)
