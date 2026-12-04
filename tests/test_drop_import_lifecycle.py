"""Screenshot OCR is single-flight, measured and recoverable after startup errors."""
import queue,unittest
from unittest.mock import Mock,patch
from drop_ui import DropEditor
from performance_stats import PerformanceStats

class DropImportLifecycleTests(unittest.TestCase):
    def editor(self):
        e=DropEditor.__new__(DropEditor)
        e.busy=False;e.result=queue.Queue();e.import_btn=Mock();e.status=Mock();e.win=Mock()
        e.rows=[{'name':'Previously confirmed'}];e.committed_text='old table'
        return e

    def test_worker_start_failure_restores_controls_and_preserves_verified_table(self):
        e=self.editor()
        with patch('drop_ui.threading.Thread',side_effect=RuntimeError('unavailable')),patch('drop_ui.diagnostic') as diagnostic:
            e.read(object())
            diagnostic.assert_called_once()
        self.assertFalse(e.busy)
        e.import_btn.config.assert_called_with(state='normal')
        self.assertIn('Could not start screenshot reader',e.status.set.call_args.args[0])
        self.assertEqual(e.committed_text,'old table')
        self.assertEqual(e.rows,[{'name':'Previously confirmed'}])
        e.win.after.assert_not_called()

    def test_single_worker_records_success_and_failure_without_touching_tk(self):
        for failure in (False,True):
            with self.subTest(failure=failure):
                e=self.editor();stats=PerformanceStats();image=object()
                with patch('drop_ui.threading.Thread') as thread,patch('drop_ui.performance',stats),patch('drop_ui.read_monster',side_effect=RuntimeError('OCR failure') if failure else None,return_value=('raw',{})) as read:
                    e.read(image);e.read(object())
                    thread.assert_called_once()
                    e.win.after.assert_called_once_with(100,e.poll)
                    e.status.reset_mock();e.import_btn.reset_mock()
                    thread.call_args.kwargs['target']()
                    read.assert_called_once_with(image)
                    e.status.set.assert_not_called();e.import_btn.config.assert_not_called()
                    ok,result=e.result.get_nowait()
                    self.assertEqual(ok,not failure)
                    measured=stats.operation('monster_import_ocr')
                    self.assertEqual(measured['calls'],1)
                    self.assertEqual(measured['errors'],int(failure))

    def test_failed_ocr_leaves_previous_confirmed_table_available(self):
        e=self.editor();e.busy=True
        e.result.put((False,'OCR failed'))
        e.poll()
        self.assertFalse(e.busy)
        self.assertEqual(e.committed_text,'old table')
        self.assertEqual(e.rows,[{'name':'Previously confirmed'}])
        e.import_btn.config.assert_called_with(state='normal')

    def test_file_dialog_rechecks_busy_before_loading_image(self):
        e=self.editor()
        def pick(**kwargs):
            e.busy=True
            return 'unused.png'
        with patch('drop_ui.filedialog.askopenfilename',side_effect=pick),patch('drop_ui.Image.open') as opened:
            e.import_image()
            opened.assert_not_called()
