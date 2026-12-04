"""Manual archive work uses SQLite off Tk and keeps lifecycle guards intact."""
import tempfile,threading,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from diagnostic_ui import DiagnosticActions
from history import Archive
from test_v016 import data

class ArchiveManualTaskTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.app=DiagnosticActions();self.app.root=Mock()
        self.app.archive=Archive(self.folder/'sessions.sqlite3')
        self.app.archive.save('a','A',data(100,20,30))
        self.app.archive_backup_lock=threading.Lock()
        self.app.running=False;self.app.pending=0;self.app.update_busy=False
        self.app.save_session=Mock(return_value=True)

    def test_check_worker_is_read_only_and_notifies_on_ui_poll(self):
        a=self.app;before=a.archive.path.read_bytes()
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo') as info,patch.object(a.archive,'inspect',wraps=a.archive.inspect) as inspect:
            a.check_session_archive()
            self.assertTrue(a.diagnostic_export_busy)
            self.assertTrue(a.archive_backup_lock.locked())
            inspect.assert_not_called();info.assert_not_called()
            thread.call_args.kwargs['target']()
            inspect.assert_called_once();info.assert_not_called()
            self.assertFalse(a.archive_backup_lock.locked())
            self.assertTrue(a.diagnostic_export_busy)
            a.root.after.call_args.args[1]()
            info.assert_called_once()
            self.assertFalse(a.diagnostic_export_busy)
        self.assertEqual(a.archive.path.read_bytes(),before)
        a.save_session.assert_not_called()

    def test_manual_backup_checkpoints_after_picker_then_writes_in_worker(self):
        a=self.app;target=self.folder/'backup.sqlite3'
        def pick(**_):
            a.save_session.assert_not_called()
            return str(target)
        with patch('diagnostic_ui.filedialog.asksaveasfilename',side_effect=pick),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo') as info:
            a.export_session_archive()
            a.save_session.assert_called_once()
            self.assertFalse(target.exists())
            self.assertTrue(a.archive_backup_lock.locked())
            thread.call_args.kwargs['target']()
            self.assertTrue(target.exists());info.assert_not_called()
            a.root.after.call_args.args[1]()
            info.assert_called_once()
        self.assertEqual(Archive(target).summary('a')['totals']['You','XP / SP'],20)
        self.assertFalse(a.archive_backup_lock.locked())
        self.assertFalse(a.diagnostic_export_busy)

    def test_picker_cancellation_and_lifecycle_change_do_not_start_worker(self):
        a=self.app
        def pick(**_):
            a.running=True
            return str(self.folder/'backup.sqlite3')
        with patch('diagnostic_ui.filedialog.asksaveasfilename',return_value=''),patch('diagnostic_ui.threading.Thread') as thread:
            a.export_session_archive();thread.assert_not_called()
        with patch('diagnostic_ui.filedialog.asksaveasfilename',side_effect=pick),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            a.export_session_archive();thread.assert_not_called()
            a.check_session_archive();thread.assert_not_called()
        a.save_session.assert_not_called()
        self.assertFalse(a.archive_backup_lock.locked())

    def test_busy_or_failed_worker_releases_lock_and_reports_error(self):
        a=self.app
        with a.archive_backup_lock,patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            a.check_session_archive();thread.assert_not_called()
        with patch('diagnostic_ui.threading.Thread',side_effect=RuntimeError('thread startup')),patch('diagnostic_ui.messagebox.showerror') as error:
            a.check_session_archive();error.assert_called_once()
            self.assertFalse(a.archive_backup_lock.locked())
            self.assertFalse(a.diagnostic_export_busy)
        with patch.object(a.archive,'inspect',side_effect=OSError('disk failure')),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror') as error:
            a.check_session_archive()
            thread.call_args.kwargs['target']()
            self.assertFalse(a.archive_backup_lock.locked())
            error.assert_not_called()
            a.root.after.call_args.args[1]()
            error.assert_called_once()
            self.assertFalse(a.diagnostic_export_busy)
