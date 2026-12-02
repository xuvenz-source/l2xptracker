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

    def make_finishing_app(self):
        from collections import Counter
        from review import ReviewQueue
        app=App.__new__(App)
        app.running=False;app.pending=2;app.closing=False
        app.inbox=queue.Queue();app.events=[];app.raw=[]
        app.reviews=ReviewQueue();app.totals=Counter();app.gaps=0
        app.session_id='session';app.started=None
        app.record_monster_context=Mock();app.update_drop_targets=Mock()
        app.start_btn=Mock();app.status=Mock()
        app.finalize_ocr_evidence=Mock(return_value=True)
        app.save_session=Mock(return_value=True);app.start=Mock();app.close=Mock()
        app.inbox.put(('done','capture'));app.inbox.put(('done','ocr'))
        return app

    def test_evidence_failure_still_saves_session_and_cancels_reset(self):
        app=self.make_finishing_app()
        app.reset_request={'pitch':18}
        app.finalize_ocr_evidence.side_effect=OSError('evidence disk error')
        app.process_inbox()
        app.save_session.assert_called_once_with(quiet=False)
        app.start.assert_not_called()
        self.assertIsNone(app.reset_request)
        self.assertEqual(app.pending,0)

    def test_evidence_failure_still_saves_session_and_cancels_close(self):
        app=self.make_finishing_app()
        app.closing=True
        app.finalize_ocr_evidence.side_effect=RuntimeError('evidence notification error')
        app.process_inbox()
        app.save_session.assert_called_once_with(quiet=False)
        app.close.assert_not_called()
        self.assertFalse(app.closing)

    def test_saved_status_widget_failure_does_not_interrupt_reset(self):
        app=self.make_finishing_app()
        request={'pitch':18}
        app.reset_request=request
        app.status.set.side_effect=RuntimeError('status widget fault')
        app.process_inbox()
        app.save_session.assert_called_once_with(quiet=False)
        app.start.assert_called_once_with(rollover=request)
        self.assertIsNone(app.reset_request)

    def test_final_save_failure_cancels_reset_and_preserves_session(self):
        app=self.make_finishing_app()
        app.reset_request={'pitch':18}
        app.save_session.return_value=False
        app.process_inbox()
        app.start.assert_not_called()
        self.assertIsNone(app.reset_request)
        self.assertEqual(app.session_id,'session')

    def test_live_experimental_worker_enables_adena_verification_without_evidence(self):
        from unittest.mock import patch
        from test_final_evidence_06317 import rows
        from chat_style import CUSTOM_COLOURS
        app=App.__new__(App)
        app.inbox=queue.Queue()
        app.session_colours=CUSTOM_COLOURS
        app.session_templates=True
        app.ocr_evidence=None
        jobs=queue.Queue()
        jobs.put(('t',[dict(rows())[8]]))
        jobs.put(None)
        with patch('tracker.BUILD_CHANNEL','experimental'),patch('tracker.single_ocr',return_value='You have obtained 102 Adena.'):
            app._worker_loop(jobs)
        kind,(stamp,line)=app.inbox.get_nowait()
        self.assertEqual(kind,'uncertain:adena')
        self.assertEqual(stamp,'t')
        self.assertIn('102 Adena',line)
        self.assertIn('108 Adena',line)
        self.assertTrue(app.inbox.empty())
