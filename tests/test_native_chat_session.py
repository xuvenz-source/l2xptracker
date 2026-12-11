import threading
import unittest
from queue import Queue
from unittest.mock import Mock,patch
import numpy as np
from capture_lifecycle import CapturePoll
from native_chat_session import NativeChatSession
from native_row_preview import ObservedRows
from session_pause import PauseGate

CTX='background_obstructed'


class NativeSessionTests(unittest.TestCase):
    def setUp(self):
        self.now=1.
        self.gate=PauseGate()
        self.halt=threading.Event();self.jobs=Queue(maxsize=1)
        self.source=Mock();self.source.terminal=None
        self.source.poll.return_value=CapturePoll('frame',1,object())
        self.shadow=Mock();self.shadow.observe.return_value=None
        self.context=Mock(return_value=CTX)
        self.target=object()
        self.region=dict(left=0,top=0,width=20,height=60)
        self.session=NativeChatSession(Mock(),self.target,self.region,15,{'item':'#00FF00'},
            self.halt,self.jobs,self.gate,lifecycle=self.source,shadow=self.shadow,
            context=self.context,clock=lambda:self.now,stamp=lambda:'stamp')
        self.assertEqual(self.session.step(),'source_baseline')

    def delivery(self,received=None):
        rows=np.ones((1,15,20,3),np.uint8);rows.setflags(write=False)
        return ObservedRows(2,0,self.now if received is None else received,CTX,rows)

    def test_context_audit_uses_revision_checked_source_and_pre_wrap_rows(self):
        from types import SimpleNamespace
        from native_context_audit import NativeContextAudit
        self.session.context_audit=NativeContextAudit()
        self.shadow.last_observation='valid'
        self.source.poll.return_value=CapturePoll('frame',1,
            SimpleNamespace(received_at=self.now,generation=0))
        self.shadow.observe.return_value=self.delivery()
        self.assertEqual(self.session.step(),'queued')
        self.jobs.get_nowait()
        self.context.side_effect=['focused',CTX]
        self.assertEqual(self.session.step(),'context_wait')
        report=self.session.report()['chat_contexts']['contexts']
        self.assertEqual(report[CTX]['physical_rows_offered'],1)
        self.assertEqual(report[CTX]['validated_fresh_frames'],1)
        self.assertEqual(report['unverified']['steps'],1)
        self.assertEqual(report['focused']['physical_rows_offered'],0)
        self.assertNotIn('stamp',str(report))

    def test_short_panel_cadence_requires_validated_frame_and_healthy_queue(self):
        self.shadow.alignment=(15,0,True);self.shadow.old=np.ones((4,15,20),bool)
        self.assertEqual(self.session.poll_interval(),.05)
        self.session.validated_frame=True
        self.assertAlmostEqual(self.session.poll_interval(),1/30)
        self.shadow.old=np.ones((9,15,20),bool)
        self.assertEqual(self.session.poll_interval(),.05)
        self.shadow.old=np.ones((4,15,20),bool)
        self.session.jobs=Queue(maxsize=4)
        self.session.jobs.put_nowait('a');self.session.jobs.put_nowait('b')
        self.assertEqual(self.session.poll_interval(),.05)
        self.halt.set()
        self.assertEqual(self.session.poll_interval(),.05)

    def test_queue_uses_existing_worker_contract(self):
        delivery=self.delivery();self.shadow.observe.return_value=delivery
        self.assertEqual(self.session.step(),'queued')
        stamp,rows=self.jobs.get_nowait()
        self.assertEqual(stamp,'stamp')
        self.assertIs(rows,delivery.rows)
        self.assertFalse(rows.flags.writeable)

    def wrap_delivery(self,seq,values,predecessor=0):
        def row(v):return np.full((15,20,3),v,np.uint8)
        return ObservedRows(seq,0,self.now,CTX,np.stack([row(v) for v in values]),row(predecessor),1)

    def enable_wrap(self):
        p=patch('native_wrap_buffer.SweepCaptureBuffer.tail',
                side_effect=lambda r,c:{1:'by using',2:'continuation'}.get(int(r[0,0,0])))
        p.start();self.addCleanup(p.stop)
        self.shadow.last_observation='valid'

    def hold_prefix(self):
        self.shadow.observe.return_value=self.wrap_delivery(2,[1])
        self.assertEqual(self.session.step(),'no_rows')
        self.assertTrue(self.jobs.empty())

    def test_wrap_pair_uses_one_ordered_ocr_job(self):
        self.enable_wrap();self.hold_prefix()
        self.now+=.1
        self.shadow.observe.return_value=self.wrap_delivery(3,[2],1)
        self.assertEqual(self.session.step(),'queued')
        _,rows=self.jobs.get_nowait()
        self.assertEqual([int(r[0,0,0]) for r in rows],[1,2])
        self.assertEqual(self.session.counts['queued_rows'],2)
        self.assertEqual(self.session.report()['wrap']['paired_prefixes'],1)

    def test_tolerated_stationary_flushes_exact_prefix_without_new_rows(self):
        self.enable_wrap();self.hold_prefix()
        self.now+=.1
        self.shadow.observe.return_value=None
        self.shadow.last_observation='stationary_tolerated'
        self.assertEqual(self.session.step(),'no_rows')
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertTrue(self.session.validated_frame)
        self.assertIsNone(self.session.wrap.pending)
        self.assertEqual(self.session.counts['queued_rows'],1)

    def test_native_opt_in_records_alignment_and_actual_queue_outcomes(self):
        from types import SimpleNamespace
        evidence=Mock();self.session.evidence=evidence;self.session.flow=evidence.consumable_flow
        self.shadow.pitch=15;self.shadow.alignment=(15,0,True)
        self.shadow.last_measurement=((15,0,True),(15,0,True),False,(60,20))
        self.shadow.last_observation='valid'
        rgb=np.ones((60,20,3),np.uint8)
        self.source.poll.return_value=CapturePoll('frame',1,SimpleNamespace(crops={'chat':rgb}))
        self.shadow.observe.return_value=self.delivery()
        self.assertEqual(self.session.step(),'queued')
        evidence.record_alignment.assert_called_once_with(15,*self.shadow.last_measurement)
        evidence.frame.assert_called_once()
        args=evidence.consumable_flow.observe_queue.call_args.args
        self.assertIs(args[0],self.shadow.observe.return_value.rows)
        self.assertTrue(args[2])
        # A distinct admitted batch, not a duplicate consumed by the wrap fence.
        self.shadow.observe.return_value=self.wrap_delivery(3,[9])
        self.assertEqual(self.session.step(),'queue_full')
        self.assertFalse(evidence.consumable_flow.observe_queue.call_args.args[2])
        evidence.frame.assert_called_once()

    def test_optional_evidence_error_does_not_block_delivery(self):
        evidence=Mock();self.session.flow=evidence.consumable_flow
        self.session.flow.observe_queue.side_effect=RuntimeError()
        self.shadow.observe.return_value=self.delivery()
        self.assertEqual(self.session.step(),'queued')
        self.assertEqual(self.session.counts['evidence_errors'],1)

    def test_tolerated_stationary_prefix_overflow_is_reported(self):
        self.enable_wrap();self.hold_prefix()
        self.jobs.put_nowait('existing')
        self.shadow.observe.return_value=None
        self.shadow.last_observation='stationary_tolerated'
        self.assertEqual(self.session.step(),'queue_full')
        self.assertEqual(self.session.counts['dropped_rows'],1)
        self.assertFalse(self.session.validated_frame)

    def test_baseline_or_gap_prefix_overflow_is_reported(self):
        for observation in ('row_baseline','overlap_gap','unaligned'):
            with self.subTest(observation=observation):
                self.setUp()
                self.enable_wrap();self.hold_prefix()
                self.jobs.put_nowait('existing')
                self.shadow.observe.return_value=None
                self.shadow.last_observation=observation
                self.assertEqual(self.session.step(),'queue_full')
                self.assertEqual(self.session.counts['dropped_rows'],1)
                self.assertIsNone(self.session.wrap.pending)
                self.assertFalse(self.session.validated_frame)

    def test_pause_flushes_admitted_prefix_without_new_rows(self):
        self.enable_wrap();self.hold_prefix()
        self.gate.toggle()
        self.assertEqual(self.session.step(),'paused')
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertEqual(self.session.step(),'paused')
        self.assertTrue(self.jobs.empty())

    def test_idle_timeout_releases_prefix(self):
        self.enable_wrap();self.hold_prefix()
        self.now+=.8;self.shadow.observe.return_value=None
        self.source.poll.return_value=CapturePoll('no_new_frame',1,None)
        self.assertEqual(self.session.step(),'queued')
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertEqual(self.session.step(),'no_rows')

    def test_close_flushes_once_even_when_halted(self):
        self.enable_wrap();self.hold_prefix();self.halt.set()
        self.session.close();self.session.close()
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertTrue(self.jobs.empty())

    def test_overflow_after_pair_counts_remaining_and_held_rows(self):
        self.enable_wrap();self.hold_prefix()
        self.now+=.1
        self.shadow.observe.return_value=self.wrap_delivery(3,[2,9,1],1)
        self.session.flow=Mock()
        self.assertEqual(self.session.step(),'queue_full')
        calls=self.session.flow.observe_queue.call_args_list
        self.assertEqual([(len(c.args[0]),c.args[2]) for c in calls],[(2,True),(1,False),(1,False)])
        _,rows=self.jobs.get_nowait()
        self.assertEqual([int(r[0,0,0]) for r in rows],[1,2])
        self.assertEqual(self.session.counts['dropped_rows'],2)
        self.assertIsNone(self.session.wrap.pending)
        self.assertFalse(self.session.validated_frame)

    def test_revision_race_flushes_only_old_prefix(self):
        self.enable_wrap();self.hold_prefix()
        def observe(*args):
            self.gate.toggle();self.gate.toggle()
            return self.wrap_delivery(3,[2],1)
        self.shadow.observe.side_effect=observe
        self.assertEqual(self.session.step(),'revision_discarded')
        _,rows=self.jobs.get_nowait()
        self.assertEqual([int(r[0,0,0]) for r in rows],[1])
        self.assertTrue(self.jobs.empty())

    def test_source_epoch_flushes_and_releases_sequence(self):
        self.enable_wrap();self.hold_prefix()
        self.source.poll.return_value=CapturePoll('frame',2,object())
        self.assertEqual(self.session.step(),'source_baseline')
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertIsNone(self.session.wrap.last_sequence)

    def test_revision_race_discards_delivery(self):
        def observe(*args):
            self.gate.toggle();self.gate.toggle()
            return self.delivery()
        self.shadow.observe.side_effect=observe
        self.assertEqual(self.session.step(),'revision_discarded')
        self.assertTrue(self.jobs.empty())

    def test_halt_race_discards_delivery(self):
        def observe(*args):
            self.halt.set()
            return self.delivery()
        self.shadow.observe.side_effect=observe
        self.assertEqual(self.session.step(),'revision_discarded')
        self.assertTrue(self.jobs.empty())

    def test_expired_after_processing(self):
        self.shadow.observe.return_value=self.delivery(self.now-1)
        self.assertEqual(self.session.step(),'expired_before_queue')
        self.assertTrue(self.jobs.empty())

    def test_backlog_is_nonblocking_and_forces_reset(self):
        self.jobs.put_nowait('existing')
        self.shadow.observe.return_value=self.delivery()
        self.assertEqual(self.session.step(),'queue_full')
        self.assertEqual(self.jobs.get_nowait(),'existing')
        self.assertEqual(self.session.counts['dropped_rows'],1)
        self.assertFalse(self.session.validated_frame)

    def test_row_baseline_cannot_advance_time_or_queue(self):
        self.shadow.last_observation='row_baseline'
        self.assertEqual(self.session.step(),'row_baseline')
        self.assertFalse(self.session.validated_frame)
        self.assertTrue(self.jobs.empty())

    def test_failed_row_delivery_forces_reset(self):
        self.shadow.last_observation='delivery_failed'
        before=self.shadow.reset_rows.call_count
        self.assertEqual(self.session.step(),'row_delivery_failed')
        self.assertEqual(self.shadow.reset_rows.call_count,before+1)
        self.assertFalse(self.session.validated_frame)
        self.assertTrue(self.jobs.empty())

    def test_focus_only_and_manual_pause(self):
        self.gate.set_focus_policy(True)
        self.assertEqual(self.session.step(),'focus_wait')
        self.source.poll.assert_called_with(paused=True)
        self.gate.toggle()
        self.assertEqual(self.session.step(),'paused')
        self.assertTrue(self.jobs.empty())

    def test_rebind_retires_source_without_opening_another(self):
        self.gate.toggle()
        self.gate.replace_binding(object(),self.region)
        self.assertEqual(self.session.step(),'binding_changed')
        self.source.close.assert_called_once()
        self.assertEqual(self.session.step(),'binding_changed')

    def test_source_epoch_resets_without_enqueue(self):
        self.source.poll.return_value=CapturePoll('frame',2,object())
        self.shadow.observe.return_value=self.delivery()
        self.assertEqual(self.session.step(),'source_baseline')
        self.assertTrue(self.jobs.empty())
        self.assertEqual(self.shadow.reset_source.call_count,2)

    def test_context_transition_discards_frame(self):
        self.context.side_effect=['focused',CTX]
        self.assertEqual(self.session.step(),'context_wait')
        self.assertTrue(self.jobs.empty())

    def test_auxiliary_close_failure_does_not_prevent_source_stop_or_chat_flush(self):
        self.enable_wrap();self.hold_prefix()
        self.session.auxiliary=Mock()
        self.session.auxiliary.close.side_effect=RuntimeError('diagnostic error')
        self.session.close()
        self.session.close()
        self.session.auxiliary.close.assert_called_once()
        self.source.close.assert_called_once()
        self.assertEqual(len(self.jobs.get_nowait()[1]),1)
        self.assertEqual(self.session.counts['aux_close_errors'],1)

    def test_chat_shutdown_failure_still_attempts_source_stop(self):
        self.shadow.reset_rows.side_effect=RuntimeError('row error')
        with self.assertRaises(RuntimeError):self.session.close()
        self.source.close.assert_called_once()

    def test_stop_failure_latches_terminal(self):
        self.source.close.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError):self.session.close()
        self.assertEqual(self.session.step(),'stop_failed')
        with self.assertRaises(RuntimeError):self.session.close()


if __name__=='__main__':unittest.main()
