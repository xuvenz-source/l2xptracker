import tempfile,unittest,threading
from pathlib import Path
from unittest.mock import Mock,patch
from preferences import load_auto_update,save_auto_update,save_focus_pause,load_focus_pause,failed_update,mark_failed_update
from update_ui import UpdateUI

class AutoUpdateTests(unittest.TestCase):
    def test_preferences_preserve_each_other(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'
            self.assertTrue(load_auto_update(p))
            save_focus_pause(True,p);save_auto_update(False,p)
            self.assertTrue(load_focus_pause(p));self.assertFalse(load_auto_update(p))
            mark_failed_update('0.99',p)
            self.assertEqual(failed_update(p),'0.99')
            self.assertFalse(load_auto_update(p));self.assertTrue(load_focus_pause(p))
    def ui(self):
        u=UpdateUI.__new__(UpdateUI);u.app=Mock()
        u.app.running=False;u.app.pending=0;u.app.selecting=False;u.app.closing=False;u.app.update_busy=False;u.app.reset_request=None
        u.app.archive_backup_lock=threading.Lock()
        u.app.auto_update=True;u.app.root.grab_current.return_value=None;u.app.root.winfo_children.return_value=[]
        u.checking=False;u.available={'version':'0.99','notes':''};u.attempted=set();u.failed_version=''
        u.begin_install=Mock();u.button=Mock()
        return u
    def test_auto_when_idle(self):
        u=self.ui();u.maybe_auto_install();u.begin_install.assert_called_once_with(u.available)
    def test_manual_mode(self):
        u=self.ui();u.app.auto_update=False;u.maybe_auto_install();u.begin_install.assert_not_called()
    def test_defers_while_busy(self):
        for name,value in [('running',True),('pending',1),('selecting',True),('closing',True),('update_busy',True)]:
            with self.subTest(name=name):
                u=self.ui();setattr(u.app,name,value);u.maybe_auto_install();u.begin_install.assert_not_called()
                setattr(u.app,name,False);u.maybe_auto_install();u.begin_install.assert_called_once()
    def test_defers_session_rollover(self):
        u=self.ui();u.app.reset_request={'pitch':19};u.maybe_auto_install();u.begin_install.assert_not_called()
        u.app.reset_request=None;u.maybe_auto_install();u.begin_install.assert_called_once()
    def test_defers_dialog(self):
        u=self.ui();u.app.root.grab_current.return_value=object()
        u.maybe_auto_install();u.begin_install.assert_not_called()
    def test_no_repeat(self):
        u=self.ui();u.attempted.add('0.99');u.maybe_auto_install();u.begin_install.assert_not_called()
        u.attempted.clear();u.failed_version='0.99';u.maybe_auto_install();u.begin_install.assert_not_called()
        u.available={'version':'1.00'};u.maybe_auto_install();u.begin_install.assert_called_once_with(u.available)
    def test_save_failure(self):
        u=self.ui();u.app.save_session.return_value=False
        UpdateUI.begin_install(u,u.available)
        self.assertFalse(u.app.update_busy);self.assertIn('0.99',u.attempted)

    def test_progress_window_failure_does_not_start_unattended_update(self):
        u=self.ui();u.app.save_session.return_value=True;u.progress_window=None;u.progress_view=None
        with patch('update_ui.tk.Toplevel',side_effect=RuntimeError('window failed')),patch('update_ui.threading.Thread') as thread:
            UpdateUI.begin_install(u,u.available)
        thread.assert_not_called()
        self.assertFalse(u.app.update_busy)
        self.assertIn('0.99',u.attempted)
        u.app.start_btn.configure.assert_called_with(state='normal')

    def test_reset_releases_busy_even_with_failed_optional_widgets(self):
        u=self.ui();u.app.update_busy=True
        u.progress_window=Mock();u.progress_window.destroy.side_effect=RuntimeError('window fault')
        u.progress_view=Mock()
        u.button.configure.side_effect=RuntimeError('button fault')
        u.app.start_btn.configure.side_effect=RuntimeError('control fault')
        u.reset()
        self.assertFalse(u.app.update_busy)
        self.assertIsNone(u.progress_window);self.assertIsNone(u.progress_view)

    def test_failed_progress_displays_cannot_block_terminal_error_processing(self):
        import queue
        u=self.ui();u.queue=queue.Queue();u.app.update_busy=True
        u.progress_window=Mock();u.progress_view=Mock()
        u.app.status.set.side_effect=RuntimeError('status fault')
        u.app.append.side_effect=RuntimeError('activity fault')
        u.progress_view.stage.side_effect=RuntimeError('stage fault')
        u.progress_view.bytes.side_effect=RuntimeError('bytes fault')
        u.queue.put(('progress','Download',False))
        u.queue.put(('bytes',(10,100),False))
        u.queue.put(('install_error','disk error',True))
        u.attempted.add('0.99')
        u.poll()
        self.assertFalse(u.app.update_busy)
        self.assertTrue(u.queue.empty())
        u.app.root.after.assert_called_once_with(200,u.poll)

    def test_failed_install_progress_display_does_not_discard_verified_stage(self):
        import queue
        u=self.ui();u.queue=queue.Queue();u.app.update_busy=True
        u.progress_window=Mock();u.progress_view=Mock()
        u.progress_view.stage.side_effect=RuntimeError('stage display failed')
        u.app.save_session.return_value=True
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'app';stage=Path(d)/'stage';stage.mkdir()
            u.queue.put(('staged',(root,stage,'0.99','experimental'),True))
            with patch('update_ui.load_update_channel',return_value='experimental'),patch('update_ui.launch_helper') as launch:
                u.poll()
            launch.assert_called_once_with(root,stage,'0.99','experimental')
            self.assertTrue(stage.exists())
            u.app.root.destroy.assert_called_once()
