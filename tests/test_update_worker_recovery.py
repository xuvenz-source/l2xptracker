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
