import threading
import unittest
from queue import Queue
from unittest.mock import Mock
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

    def test_queue_uses_existing_worker_contract(self):
        delivery=self.delivery();self.shadow.observe.return_value=delivery
        self.assertEqual(self.session.step(),'queued')
        stamp,rows=self.jobs.get_nowait()
        self.assertEqual(stamp,'stamp')
        self.assertIs(rows,delivery.rows)
        self.assertFalse(rows.flags.writeable)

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

    def test_stop_failure_latches_terminal(self):
        self.source.close.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError):self.session.close()
        self.assertEqual(self.session.step(),'stop_failed')
        with self.assertRaises(RuntimeError):self.session.close()


if __name__=='__main__':unittest.main()
