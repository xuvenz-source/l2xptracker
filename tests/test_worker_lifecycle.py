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


    def test_unread_jobs_release_pixels_and_do_not_count_sentinel(self):
        from worker_lifecycle import discard_unread_jobs
        import numpy as np
        import weakref,gc
        jobs=queue.Queue()
        pixels=np.zeros((3,17,100,3),np.uint8)
        ref=weakref.ref(pixels)
        jobs.put(('stamp',pixels));del pixels
        jobs.put(('later',np.zeros((2,17,100,3),np.uint8)))
        jobs.put(None)
        self.assertEqual(discard_unread_jobs(jobs),(2,5))
        gc.collect()
        self.assertIsNone(ref())
        self.assertTrue(jobs.empty())
        self.assertEqual(discard_unread_jobs(jobs),(0,0))

    def test_finished_session_reports_unread_rows_before_save(self):
        import numpy as np
        app=self.make_finishing_app()
        app.jobs=queue.Queue()
        app.jobs.put(('old',np.zeros((3,17,100,3),np.uint8)))
        app.jobs.put(None)
        app.refresh_totals=Mock()
        saved=[]
        app.save_session.side_effect=lambda **kw:saved.append(list(app.raw)) or True
        app.process_inbox()
        self.assertTrue(app.jobs.empty())
        self.assertEqual(app.gaps,1)
        self.assertEqual(app.events,[])
        self.assertEqual(len(saved),1)
        self.assertIn('3 unread physical rows in 1 capture batches',saved[0][0][2])

    def test_final_capture_flush_failure_still_signals_end_and_completion(self):
        from unittest.mock import patch
        app=App.__new__(App)
        app.active_seconds=0;app.inbox=queue.Queue();app.ocr_exited=threading.Event()
        halt=threading.Event();halt.set()
        jobs=queue.Queue()
        with patch('tracker.Windows'),patch('tracker.mss.mss'),patch('tracker.SweepCaptureBuffer') as buffer:
            buffer.return_value.flush.side_effect=RuntimeError('flush failed')
            app.capture(Mock(),{},17,halt,jobs,Mock())
        self.assertIsNone(jobs.get_nowait())
        self.assertEqual(app.inbox.get_nowait(),('gap','Could not flush the final pending chat row.'))
        self.assertEqual(app.inbox.get_nowait(),('done','capture'))
        self.assertTrue(app.inbox.empty())

    def test_derived_totals_error_does_not_skip_completion_or_archive(self):
        from unittest.mock import patch
        app=self.make_finishing_app()
        app.inbox=queue.Queue()
        app.inbox.put(('line',('stamp','You have obtained 111 Adena.')))
        app.inbox.put(('done','capture'));app.inbox.put(('done','ocr'))
        app.refresh_totals=Mock(side_effect=RuntimeError('derived report failed'))
        with patch('tracker.diagnostic'):
            app.process_inbox()
        self.assertEqual(app.pending,0)
        self.assertEqual(app.totals['You','Adena'],111)
        self.assertEqual(len(app.events),1)
        self.assertTrue(app._inbox_totals_dirty)
        app.save_session.assert_called_once_with(quiet=False)
        app.finalize_ocr_evidence.assert_called_once()
        # The stored source events survive and can rebuild the presentation.
        app.refresh_totals.side_effect=None
        app.presentation_guard=__import__('presentation_guard').PresentationGuard(Mock(),Mock())
        app.process_inbox()
        self.assertFalse(app._inbox_totals_dirty)
        self.assertEqual(len(app.events),1)

    def test_duplicate_and_unknown_completion_never_finish_session_early(self):
        app=self.make_finishing_app()
        app.inbox=queue.Queue()
        for message in [('done','capture'),('done','capture'),('done','unknown')]:
            app.inbox.put(message)
        app.process_inbox()
        self.assertEqual(app.pending,1)
        app.save_session.assert_not_called()
        app.finalize_ocr_evidence.assert_not_called()
        app.inbox.put(('line',('stamp','You have obtained 111 Adena.')))
        app.inbox.put(('done','ocr'))
        app.inbox.put(('done','ocr'))
        app.refresh_totals=Mock()
        app.process_inbox()
        self.assertEqual(app.pending,0)
        self.assertEqual(app.totals['You','Adena'],111)
        app.finalize_ocr_evidence.assert_called_once()
        app.save_session.assert_called_once_with(quiet=False)
        app.inbox.put(('done','capture'))
        app.process_inbox()
        self.assertEqual(app.pending,0)
        app.save_session.assert_called_once()

    def test_optional_status_update_failure_does_not_interrupt_inbox(self):
        app=self.make_finishing_app()
        app.running=True
        app.pause_gate=Mock();app.pause_gate.snapshot.return_value=(False,0)
        app.status.set.side_effect=RuntimeError('status display fault')
        app.stop=Mock(side_effect=lambda:setattr(app,'running',False))
        app.inbox=queue.Queue()
        app.inbox.put(('status','Tracking game'))
        app.inbox.put(('line',('stamp','You have obtained 111 Adena.')))
        app.inbox.put(('done','capture'));app.inbox.put(('done','ocr'))
        app.refresh_totals=Mock()
        app.process_inbox()
        self.assertEqual(app.pending,0)
        self.assertEqual(app.totals['You','Adena'],111)
        app.save_session.assert_called_once_with(quiet=False)

    def test_resource_export_exception_does_not_skip_final_checkpoint(self):
        app=self.make_finishing_app()
        app.save_resource_diagnostics=Mock(side_effect=RuntimeError('optional export fault'))
        app.process_inbox()
        self.assertEqual(app.pending,0)
        app.save_resource_diagnostics.assert_called_once()
        app.save_session.assert_called_once_with(quiet=False)

    def test_shutdown_survives_optional_preferences_and_resource_export_faults(self):
        app=App.__new__(App)
        app.running=False;app.pending=0;app.hud=Mock();app.root=Mock()
        app.save_session=Mock(return_value=True)
        app.hud_opacity_save_job='after-id'
        app.flush_hud_opacity=Mock(side_effect=RuntimeError('opacity fault'))
        app.save_resource_diagnostics=Mock(side_effect=RuntimeError('resource fault'))
        self.assertTrue(app.close())
        app.save_session.assert_called_once()
        app.flush_hud_opacity.assert_called_once()
        app.hud.close.assert_called_once()
        app.save_resource_diagnostics.assert_called_once()
        app.root.destroy.assert_called_once()

    def test_tick_still_stops_capture_when_error_status_widget_fails(self):
        app=App.__new__(App)
        app.running=True;app.root=Mock();app.status=Mock()
        app.status.set.side_effect=RuntimeError('display fault')
        app.process_inbox=Mock(side_effect=RuntimeError('accounting fault'))
        app.stop=Mock()
        app.tick()
        app.stop.assert_called_once()
        app.root.after.assert_called_once_with(100,app.tick)

    def test_hud_position_save_and_warning_failure_preserve_previous_preferences(self):
        from unittest.mock import patch
        app=App.__new__(App);app.saved={'hud_position':[1,2]};app.append=Mock(side_effect=RuntimeError('log fault'))
        with patch('tracker.settings.save',side_effect=OSError('disk fault')):
            app.save_hud_position((10,20))
        self.assertEqual(app.saved,{'hud_position':[1,2]})
        app.append.assert_called_once()
