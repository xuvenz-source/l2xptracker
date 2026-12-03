"""Reuse Win32 bindings, never capture decisions or game window metadata."""
import unittest
from unittest.mock import Mock,patch
import window_focus as focus

class WindowBindingTests(unittest.TestCase):
    def setUp(self):
        focus._user32_bindings.cache_clear();focus._dwm_binding.cache_clear()
        self.addCleanup(focus._user32_bindings.cache_clear)
        self.addCleanup(focus._dwm_binding.cache_clear)
        self.user=Mock();self.dwm=Mock();self.callback=Mock()

    def test_repeated_capture_wrappers_share_bindings_but_query_fresh_state(self):
        self.user.GetForegroundWindow.side_effect=[100,200]
        self.user.IsWindow.return_value=True
        self.user.IsWindowVisible.return_value=True
        self.user.IsIconic.side_effect=[False,True]
        with patch.object(focus.os,'name','nt'),patch.object(focus.ctypes,'WinDLL',side_effect=[self.user,self.dwm],create=True) as dll,patch.object(focus.ctypes,'WINFUNCTYPE',return_value=self.callback,create=True) as callback:
            first=focus.Windows()
            for _ in range(100):last=focus.Windows()
            self.assertIs(first.u,last.u)
            self.assertIs(first.enum_callback,last.enum_callback)
            self.assertIs(first.dwm,last.dwm)
            self.assertEqual(dll.call_count,2)
            callback.assert_called_once()
            self.assertEqual(first.foreground(),100)
            self.assertEqual(last.foreground(),200)
            self.assertTrue(first.usable(100))
            self.assertFalse(last.usable(100))

    def test_optional_dwm_setup_failure_retries_without_reloading_user32(self):
        with patch.object(focus.os,'name','nt'),patch.object(focus.ctypes,'WinDLL',side_effect=[self.user,OSError('unavailable'),self.dwm],create=True) as dll,patch.object(focus.ctypes,'WINFUNCTYPE',return_value=self.callback,create=True):
            first=focus.Windows();second=focus.Windows();third=focus.Windows()
            self.assertIsNone(first.dwm)
            self.assertIs(second.dwm,third.dwm)
            self.assertIs(first.u,third.u)
            self.assertEqual(dll.call_count,3)

    def test_failed_user32_setup_is_not_cached(self):
        with patch.object(focus.os,'name','nt'),patch.object(focus.ctypes,'WinDLL',side_effect=[OSError('unavailable'),self.user,self.dwm],create=True) as dll,patch.object(focus.ctypes,'WINFUNCTYPE',return_value=self.callback,create=True):
            with self.assertRaises(OSError):focus.Windows()
            self.assertIs(focus.Windows().u,self.user)
            self.assertEqual(dll.call_count,3)

    def test_non_windows_guard_precedes_cached_bindings(self):
        with patch.object(focus.os,'name','nt'),patch.object(focus.ctypes,'WinDLL',side_effect=[self.user,self.dwm],create=True),patch.object(focus.ctypes,'WINFUNCTYPE',return_value=self.callback,create=True):
            focus.Windows()
        with patch.object(focus.os,'name','posix'):
            with self.assertRaisesRegex(RuntimeError,'requires Windows'):focus.Windows()
