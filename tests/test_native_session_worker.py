import threading
import unittest
from queue import Queue
from types import SimpleNamespace
from unittest.mock import Mock,patch
from session_pause import PauseGate
from native_session_worker import run_native_session

class NativeWorkerTests(unittest.TestCase):
    def setUp(self):
        self.halt=threading.Event();self.jobs=Queue();self.gate=PauseGate()
        self.app=SimpleNamespace(session_colours={'item':'#00FF00'},active_seconds=0.,
                                 inbox=Queue(),ocr_exited=threading.Event())
        self.now=1.
        self.session=Mock();self.session.terminal=None;self.session.revision=0
        self.session.counts={'queued':0};self.session.validated_frame=True
        self.session.report.return_value={'counts':{}}
        def step():
            self.session.last_poll=SimpleNamespace(status='frame',batch=SimpleNamespace(received_at=self.now))
            return 'no_rows'
        self.session.step.side_effect=step
        self.calls=0
    def wait(self,delay):
        self.now+=.05;self.calls+=1
        if self.calls==3:self.halt.set()
    def run_worker(self):
        run_native_session(self.app,object(),{},15,self.halt,self.jobs,self.gate,
            api_factory=Mock(),session_factory=Mock(return_value=self.session),
            clock=lambda:self.now,wait=self.wait)
    def messages(self):
        return list(self.app.inbox.queue)
    def test_normal_shutdown_and_timing(self):
        self.run_worker()
        self.assertAlmostEqual(self.app.active_seconds,.1)
        self.session.close.assert_called_once_with()
        self.assertIsNone(self.jobs.get_nowait())
        self.assertEqual(self.messages()[-1],('done','capture'))
        self.assertEqual(self.app.native_chat_report['worker_terminal'],None)
    def test_opt_in_live_report_detached_and_final_replaces_it(self):
        self.app.ocr_evidence=object()
        source={'counts':{'queued_rows':1}}
        self.session.report.return_value=source
        observed=[]
        def wait(delay):
            report=self.app.native_chat_report
            observed.append(report)
            source['counts']['queued_rows']+=1
            self.wait(delay)
        run_native_session(self.app,object(),{},15,self.halt,self.jobs,self.gate,
            api_factory=Mock(),session_factory=Mock(return_value=self.session),
            clock=lambda:self.now,wait=wait)
        self.assertEqual(observed[0]['report_phase'],'live')
        self.assertEqual(observed[0]['counts']['queued_rows'],1)
        self.assertIs(observed[0],observed[-1])
        self.assertEqual(self.app.native_chat_report['report_phase'],'final')
        self.assertEqual(self.app.native_chat_report['counts']['queued_rows'],4)
        self.assertEqual(self.session.report.call_count,2)

    def test_without_evidence_only_final_report_is_published(self):
        self.run_worker()
        self.session.report.assert_called_once_with()
        self.assertEqual(self.app.native_chat_report['report_phase'],'final')

    def test_stop_failure_latched(self):
        self.session.close.side_effect=RuntimeError()
        self.run_worker()
        self.assertTrue(self.app.native_capture_stop_failed)
        self.assertEqual(self.app.native_chat_report['worker_terminal'],'stop_failed')
        self.assertIsNone(self.jobs.get_nowait())
    def test_final_flush_drop_accounted_before_sentinel(self):
        def close():
            self.session.counts['dropped_rows']=1
        self.session.close.side_effect=close
        with patch('native_session_worker.performance.record_drop') as drop:
            self.run_worker()
        drop.assert_called_once_with(1)
        self.assertIsNone(self.jobs.get_nowait())
        self.assertTrue(any('during shutdown' in msg for kind,msg in self.messages() if kind=='gap'))

    def test_exception_still_signals_worker(self):
        self.session.step.side_effect=RuntimeError()
        self.run_worker()
        self.assertTrue(self.halt.is_set())
        self.assertIsNone(self.jobs.get_nowait())
        self.assertEqual(self.messages()[-1],('done','capture'))
    def test_terminal_no_desktop_fallback(self):
        self.session.step.side_effect=None
        self.session.terminal='retry_exhausted'
        self.session.step.return_value='retry_exhausted'
        self.run_worker()
        self.assertTrue(self.halt.is_set())
        self.assertEqual(self.app.native_chat_report['worker_terminal'],'retry_exhausted')
    def test_unvalidated_frames_do_not_advance_time(self):
        self.session.validated_frame=False
        self.run_worker()
        self.assertEqual(self.app.active_seconds,0.)
    def test_discontinuities_do_not_bridge_active_time(self):
        for gap in ('row_baseline','row_delivery_failed','queue_full'):
            with self.subTest(gap=gap):
                self.setUp()
                statuses=iter(('no_rows',gap,'no_rows'))
                step=self.session.step.side_effect
                def next_step():
                    step()
                    return next(statuses)
                self.session.step.side_effect=next_step
                self.run_worker()
                self.assertEqual(self.app.active_seconds,0.)
                self.assertTrue(any(kind=='gap' for kind,_ in self.messages()))

    def test_active_time_uses_receipt_not_processing_time(self):
        frames=iter(((1.,.01),(1.1,.07),(1.2,.04)))
        def step():
            received,latency=next(frames)
            self.now=received+latency
            self.session.last_poll=SimpleNamespace(status='frame',
                batch=SimpleNamespace(received_at=received))
            return 'no_rows'
        self.session.step.side_effect=step
        # Receipt/processing schedules remain monotonic in the test.
        self.run_worker()
        self.assertAlmostEqual(self.app.active_seconds,.2)

    def test_invalid_fresh_frame_breaks_timing_even_with_no_rows(self):
        step=self.session.step.side_effect
        def next_step():
            self.session.validated_frame=self.calls!=1
            return step()
        self.session.step.side_effect=next_step
        self.run_worker()
        self.assertEqual(self.app.active_seconds,0.)
        self.assertIn(('capture_state','WAITING FOR CHAT'),self.messages())

    def test_wait_reason_is_visible_and_rate_limited(self):
        step=self.session.step.side_effect
        def waiting():
            step()
            return 'row_gap'
        self.session.step.side_effect=waiting
        self.run_worker()
        reasons=[msg for kind,msg in self.messages() if kind=='status' and 'overlap' in msg]
        self.assertEqual(len(reasons),1)

    def test_initialization_failure_still_exports_scalar_reason(self):
        run_native_session(self.app,object(),{},15,self.halt,self.jobs,self.gate,
            api_factory=Mock(),session_factory=Mock(side_effect=RuntimeError()),
            clock=lambda:self.now,wait=self.wait)
        self.assertTrue(self.app.native_chat_report['initialization_failed'])
        self.assertEqual(self.app.native_chat_report['worker_terminal'],'worker_error')
        self.assertIsNone(self.jobs.get_nowait())

    def test_paused_time_not_counted(self):
        self.gate.toggle()
        self.run_worker()
        self.assertEqual(self.app.active_seconds,0.)

if __name__=='__main__':unittest.main()
