import queue
import threading
import unittest
from unittest.mock import Mock
from worker_lifecycle import signal_end
from tracker import App


class WorkerLifecycleTests(unittest.TestCase):
    def test_sentinel_follows_buffered_jobs(self):
        jobs=queue.Queue(maxsize=2)
        jobs.put('first')
        self.assertTrue(signal_end(jobs,threading.Event()))
        self.assertEqual(jobs.get_nowait(),'first')
        self.assertIsNone(jobs.get_nowait())

    def test_full_queue_with_dead_reader(self):
        jobs=queue.Queue(maxsize=1)
        jobs.put('buffered')
        exited=threading.Event()
        exited.set()
        self.assertFalse(signal_end(jobs,exited))
        self.assertEqual(jobs.get_nowait(),'buffered')

    def test_worker_failure_signals_completion(self):
        app=App.__new__(App)
        app.halt=threading.Event()
        app.ocr_exited=threading.Event()
        app.inbox=queue.Queue()
        app._worker_loop=Mock(side_effect=RuntimeError('simulated worker failure'))
        app.worker(queue.Queue())
        self.assertTrue(app.halt.is_set())
        self.assertTrue(app.ocr_exited.is_set())
        self.assertEqual(app.inbox.get_nowait()[0],'gap')
        self.assertEqual(app.inbox.get_nowait(),('done','ocr'))
        self.assertTrue(app.inbox.empty())

    def test_normal_worker_completion(self):
        app=App.__new__(App)
        app.inbox=queue.Queue()
        app.ocr_exited=threading.Event()
        jobs=queue.Queue()
        jobs.put(None)
        app.worker(jobs)
        self.assertTrue(app.ocr_exited.is_set())
        self.assertEqual(app.inbox.get_nowait(),('done','ocr'))
        self.assertTrue(app.inbox.empty())

    def test_preparation_failure_completes_both_unstarted_workers(self):
        from unittest.mock import patch
        app=App.__new__(App)
        app.running=True;app.pending=2;app.halt=threading.Event()
        app.inbox=queue.Queue();app.jobs=queue.Queue()
        app.record_monster_context=Mock()
        app.ocr_evidence=Mock();app.ocr_evidence_saved='old evidence'
        app.stop_btn=Mock();app.pause_btn=Mock();app.reset_btn=Mock()
        app.status=Mock();app.hud=None
        with patch('tracker.load_numeric_templates',side_effect=OSError('preferences unavailable')), \
             patch('tracker.threading.Thread') as thread:
            app.start_session_workers(18,None)
        thread.assert_not_called()
        self.assertTrue(app.halt.is_set())
        self.assertFalse(app.running)
        self.assertTrue(app.ocr_exited.is_set())
        self.assertIsNone(app.ocr_evidence)
        self.assertIsNone(app.ocr_evidence_saved)
        self.assertEqual(app.inbox.get_nowait()[0],'gap')
        self.assertEqual(app.inbox.get_nowait(),('done','ocr'))
        self.assertEqual(app.inbox.get_nowait(),('done','capture'))
        self.assertTrue(app.inbox.empty())

    def test_stop_controls_fail_independently(self):
        app=App.__new__(App)
        app.running=True;app.halt=threading.Event()
        app.stop_btn=Mock();app.stop_btn.config.side_effect=RuntimeError('widget fault')
        app.pause_btn=Mock();app.reset_btn=Mock();app.status=Mock();app.hud=Mock()
        app.stop()
        self.assertTrue(app.halt.is_set())
        self.assertFalse(app.running)
        self.assertIsNotNone(app.session_end)
        app.pause_btn.config.assert_called_once_with(text='Pause',state='disabled')
        app.status.set.assert_called_once()
        app.hud.hide.assert_called_once()
        app.reset_btn.config.assert_called_once_with(state='disabled')

    def test_close_signals_stop_even_if_start_button_is_broken(self):
        app=App.__new__(App)
        app.running=True;app.pending=2;app.closing=False
        app.start_btn=Mock();app.start_btn.config.side_effect=RuntimeError('widget fault')
        app.stop=Mock();app.status=Mock()
        app.close()
        self.assertTrue(app.closing)
        app.stop.assert_called_once()
        app.status.set.assert_called_once()

    def test_final_close_survives_hud_cleanup_failure(self):
        app=App.__new__(App)
        app.running=False;app.pending=0
        app.save_session=Mock(return_value=True)
        app.root=Mock();app.hud=Mock()
        app.hud.close.side_effect=RuntimeError('native window fault')
        self.assertTrue(app.close())
        app.save_session.assert_called_once()
        app.root.destroy.assert_called_once()

    def test_final_player_display_failure_cannot_skip_session_save(self):
        from collections import Counter
        from review import ReviewQueue
        from presentation_guard import PresentationGuard
        app=App.__new__(App)
        app.running=False;app.pending=2;app.closing=False
        app.inbox=queue.Queue();app.events=[];app.raw=[]
        app.reviews=ReviewQueue();app.totals=Counter();app.gaps=0
        app.session_id='session';app.started=None
        app.record_monster_context=Mock();app.update_drop_targets=Mock()
        app.start_btn=Mock();app.status=Mock()
        app.player=Mock();app.player.tick.side_effect=RuntimeError('status display fault')
        app.finalize_ocr_evidence=Mock(return_value=True)
        app.save_session=Mock(return_value=True)
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        app.inbox.put(('done','capture'));app.inbox.put(('done','ocr'))
        app.process_inbox()
        self.assertEqual(app.pending,0)
        app.finalize_ocr_evidence.assert_called_once()
        app.save_session.assert_called_once_with(quiet=False)
        self.assertEqual(app.player.tick.call_args_list[0].kwargs,{'finished':True})

    def test_clear_activity_log_restores_read_only_state_after_failure(self):
        app=App.__new__(App)
        app.log=Mock();app.log.delete.side_effect=RuntimeError('log fault')
        with self.assertRaises(RuntimeError):app.clear_activity_log()
        self.assertEqual(app.log.config.call_args_list[-1].kwargs,{'state':'disabled'})

