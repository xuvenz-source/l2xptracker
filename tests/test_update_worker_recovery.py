"""Update worker startup errors must not trap users in disabled UI states."""
import queue,unittest
from unittest.mock import Mock,patch
from startup_update import StartupUpdater
from update_ui import UpdateUI

class UpdateWorkerRecoveryTests(unittest.TestCase):
    def test_startup_check_failure_still_allows_opening_tracker(self):
        root=Mock();opened=Mock()
        with patch('startup_update.UpdateView'),patch('startup_update.threading.Thread',side_effect=RuntimeError('unavailable')):
            u=StartupUpdater(root,opened)
        u.poll()
        self.assertEqual(u.state,'error')
        self.assertIn('Could not start update check',u.view.error.call_args.args[0])
        u.continue_tracker()
        opened.assert_called_once()
        self.assertEqual(u.state,'closed')

    def test_startup_install_failure_restores_continue_action(self):
        root=Mock();opened=Mock()
        with patch('startup_update.UpdateView'),patch('startup_update.threading.Thread'):
            u=StartupUpdater(root,opened)
        u.state='offer';u.info={'version':'0.99'}
        with patch('startup_update.threading.Thread') as thread:
            thread.return_value.start.side_effect=RuntimeError('unavailable')
            u.install()
        self.assertEqual(u.state,'installing')
        u.poll()
        self.assertEqual(u.state,'error')
        self.assertIn('Could not start update download',u.view.error.call_args.args[0])
        u.continue_tracker()
        opened.assert_called_once()

    def ui(self):
        # Never let the real Tk messagebox run against a Mock root: Tk's
        # temporary-root cleanup may call destroy on that mock.
        warning=patch('update_ui.messagebox.showwarning')
        self.warning=warning.start();self.addCleanup(warning.stop)
        u=UpdateUI.__new__(UpdateUI);u.app=Mock()
        u.app.auto_update=False;u.app.update_busy=False
        u.app.save_session.return_value=True
        u.queue=queue.Queue();u.button=Mock();u.frozen=True;u.checking=False
        u.available={'version':'0.99','notes':'','channel':'experimental'}
        u.failed_version='';u.attempted=set()
        u.progress_window=None;u.progress_view=None
        u.idle=Mock(return_value=True)
        return u

    def test_integrated_check_failure_restores_check_button(self):
        u=self.ui()
        with patch('update_ui.load_update_channel',return_value='experimental'),patch('update_ui.threading.Thread',side_effect=RuntimeError('unavailable')),patch('update_ui.messagebox.showwarning') as warning:
            u.check(True);u.poll()
        self.assertFalse(u.checking)
        warning.assert_called_once()
        self.assertIn('Could not start update check',warning.call_args.args[1])
        self.assertEqual(u.button.configure.call_args.kwargs['state'],'normal')

    def test_integrated_install_failure_clears_busy_and_prevents_auto_retry(self):
        u=self.ui()
        with patch('update_ui.tk.Toplevel'),patch('update_ui.UpdateView'),patch('update_ui.threading.Thread') as thread:
            thread.return_value.start.side_effect=RuntimeError('unavailable')
            u.begin_install(u.available)
            self.assertTrue(u.app.update_busy)
            u.poll()
        self.assertFalse(u.app.update_busy)
        self.assertIsNone(u.progress_window)
        self.assertIn('0.99',u.attempted)
        u.app.start_btn.configure.assert_called_with(state='normal')
        self.assertIn('Update failed',u.app.status.set.call_args.args[0])

    def test_manual_confirmation_does_not_install_superseded_offer(self):
        for change in ('channel','offer','checking'):
            with self.subTest(change=change):
                u=self.ui();u.begin_install=Mock()
                def confirm(*args,**kwargs):
                    if change=='offer':u.available=dict(u.available,version='1.00')
                    if change=='checking':u.checking=True
                    return True
                channel='stable' if change=='channel' else 'experimental'
                with patch('update_ui.messagebox.askyesno',side_effect=confirm),patch('update_ui.load_update_channel',return_value=channel):
                    u.manual_offer()
                u.begin_install.assert_not_called()
                self.assertIn('offer changed',u.app.status.set.call_args.args[0])

    def test_unchanged_manual_confirmation_still_installs(self):
        u=self.ui();u.begin_install=Mock()
        with patch('update_ui.messagebox.askyesno',return_value=True),patch('update_ui.load_update_channel',return_value='experimental'):
            u.manual_offer()
        u.begin_install.assert_called_once_with(u.available)

    def test_removed_release_returns_to_check_instead_of_retrying_dead_offer(self):
        from urllib.error import HTTPError
        for code in (404,410,503):
            with self.subTest(code=code):
                u=self.ui()
                with patch('update_ui.tk.Toplevel'),patch('update_ui.UpdateView'),patch('update_ui.threading.Thread') as thread,patch('update_ui.stage_update',side_effect=HTTPError('https://example.invalid/package',code,'unavailable',None,None)):
                    u.begin_install(u.available)
                    thread.call_args.kwargs['target']()
                    u.poll()
                self.assertFalse(u.app.update_busy)
                if code in (404,410):
                    self.assertIsNone(u.available)
                    self.assertEqual(u.button.configure.call_args.kwargs['text'],'Check for updates')
                    self.assertIn('no longer available',u.app.status.set.call_args.args[0])
                else:
                    self.assertIsNotNone(u.available)
                    self.assertEqual(u.button.configure.call_args.kwargs['text'],'Retry update v0.99')
                u.app.save_session.assert_called_once()

    def test_removed_startup_offer_explains_how_to_recheck(self):
        from urllib.error import HTTPError
        root=Mock();opened=Mock()
        with patch('startup_update.UpdateView'),patch('startup_update.threading.Thread'):
            u=StartupUpdater(root,opened)
        u.state='offer';u.info={'version':'0.99'}
        with patch('startup_update.threading.Thread') as thread,patch('startup_update.stage_update',side_effect=HTTPError('https://example.invalid/package',404,'missing',None,None)):
            u.install();thread.call_args.kwargs['target']();u.poll()
        self.assertEqual(u.state,'error')
        self.assertIn('check for updates again',u.view.error.call_args.args[0])
        u.continue_tracker();opened.assert_called_once()

    def test_startup_rechecks_selected_channel_before_helper_handoff(self):
        from pathlib import Path
        for channel in ('stable','experimental'):
            with self.subTest(channel=channel):
                root=Mock();opened=Mock()
                with patch('startup_update.UpdateView'),patch('startup_update.threading.Thread'):
                    u=StartupUpdater(root,opened)
                u.state='installing';staging=Path('test-stage')
                u.q.put(('staged',(Path('installation'),staging,'0.99','experimental')))
                with patch('startup_update.load_update_channel',return_value=channel),patch('startup_update.launch_helper') as launch,patch('startup_update.shutil.rmtree') as remove:
                    u.poll()
                if channel=='stable':
                    launch.assert_not_called()
                    remove.assert_called_once_with(staging,ignore_errors=True)
                    self.assertEqual(u.state,'error')
                    root.destroy.assert_not_called()
                else:
                    launch.assert_called_once_with(Path('installation'),staging,'0.99','experimental')
                    remove.assert_not_called()
                    root.destroy.assert_called_once()

    def test_dashboard_rechecks_channel_after_final_save(self):
        from pathlib import Path
        for change in (False,True):
            with self.subTest(change=change):
                u=self.ui();u.app.update_busy=True;u.app.hud=None;staging=Path('test-stage')
                u.queue.put(('staged',(Path('installation'),staging,'0.99','experimental'),True))
                def save():
                    if change:channel.return_value='stable'
                    return True
                u.app.save_session.side_effect=save
                with patch('update_ui.load_update_channel',return_value='experimental') as channel,patch('update_ui.launch_helper') as launch,patch('update_ui.shutil.rmtree') as remove:
                    u.poll()
                if change:
                    launch.assert_not_called()
                    remove.assert_called_once_with(staging,ignore_errors=True)
                    self.assertFalse(u.app.update_busy)
                    self.assertIsNone(u.available)
                    u.app.root.destroy.assert_not_called()
                    self.assertIn('Update channel changed',u.app.append.call_args.args[0])
                    self.warning.assert_called_once()
                    self.assertIn('Update channel changed',self.warning.call_args.args[1])
                else:
                    launch.assert_called_once_with(Path('installation'),staging,'0.99','experimental')
                    remove.assert_not_called()
                    u.app.root.destroy.assert_called_once()


    def test_integrated_sharing_error_is_visible_and_retains_tracker(self):
        u=self.ui()
        error=PermissionError('sharing violation')
        error.winerror=32
        with patch('update_ui.tk.Toplevel'),patch('update_ui.UpdateView'),patch('update_ui.threading.Thread') as thread,patch('update_ui.stage_update',side_effect=error):
            u.begin_install(u.available)
            thread.call_args.kwargs['target']()
            u.poll()
        self.warning.assert_called_once()
        message=self.warning.call_args.args[1]
        self.assertIn('diagnostics',message)
        self.assertIn('sharing violation',message)
        self.assertFalse(u.app.update_busy)
        u.app.root.destroy.assert_not_called()


    def test_startup_sharing_error_explains_close_diagnostics_and_allows_tracker(self):
        root=Mock();opened=Mock()
        with patch('startup_update.UpdateView'),patch('startup_update.threading.Thread'):
            u=StartupUpdater(root,opened)
        u.state='offer';u.info={'version':'0.99'}
        error=PermissionError('sharing violation');error.winerror=32
        with patch('startup_update.threading.Thread') as thread,patch('startup_update.stage_update',side_effect=error):
            u.install();thread.call_args.kwargs['target']();u.poll()
        self.assertEqual(u.state,'error')
        self.assertIn('diagnostics',u.view.error.call_args.args[0])
        self.assertIn('sharing violation',u.view.error.call_args.args[0])
        u.continue_tracker();opened.assert_called_once()
