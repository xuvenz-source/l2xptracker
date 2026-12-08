import unittest
from unittest.mock import Mock,patch
import numpy as np
from target_capture import TargetCaptureWorker
from target_lifecycle import TargetCaptureLifecycle
from window_focus import Target


class TargetLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.reader=Mock(return_value='Pincher')
        self.worker=TargetCaptureWorker(reader=self.reader)
        self.owner=TargetCaptureLifecycle(self.worker)
        self.target=Target(1,2,'L2',800,600,'Game')
        self.cal=dict(schema=1,enabled=True,title='L2',window_class='Game',
                      width=800,height=600,frame=dict(left=20,top=20,width=100,height=30),
                      name=dict(left=2,top=2,width=80,height=14))
        self.rgb=np.zeros((30,100,3),np.uint8)
        self.guard=Mock(return_value=self.rgb)
        self.policy=Mock(return_value=('run',1))
        self.clock=Mock()
        self.wall=Mock()
        self.owner.begin('first')

    def sample(self,t):
        self.clock.return_value=t
        self.wall.return_value=f'2026-12-08T07:00:{t:06.3f}'
        with patch('target_lifecycle.guarded_target_capture',self.guard):
            return self.owner.sample(None,self.target,self.cal,{},None,
                                     self.policy,self.clock,self.wall)

    def test_confirm_only_distinct_frames_and_detached_snapshot(self):
        with patch('target_capture.threading.Thread') as thread:
            self.assertIsNone(self.owner.snapshot())
            self.assertFalse(self.sample(1))
            thread.call_args.kwargs['target']()
            self.assertFalse(self.sample(1.1))
            self.assertFalse(self.sample(2))
            thread.call_args.kwargs['target']()
            self.assertTrue(self.sample(2.1))
            self.assertFalse(self.sample(3))
            thread.call_args.kwargs['target']()
            self.assertTrue(self.sample(3.1))
            data=self.owner.snapshot()
            self.assertEqual(data['spans'],[dict(name='Pincher',
                start='2026-12-08T07:00:02.000000',end='2026-12-08T07:00:03.000000')])
            data['spans'].clear()
            self.assertEqual(len(self.owner.finish(3.2)['spans']),1)
            self.assertIsNone(self.owner.snapshot())
            self.assertFalse(self.sample(4))
            self.assertEqual(self.owner.diagnostics()['confirmed'],2)
            self.assertEqual(thread.call_count,3)

    def test_changed_crop_before_drain_invalidates_ready_result(self):
        with patch('target_capture.threading.Thread') as thread:
            self.sample(1);thread.call_args.kwargs['target']()
            self.sample(1.1)
            self.sample(2);thread.call_args.kwargs['target']()
            self.rgb[3,3]=255
            self.assertFalse(self.sample(2.1))
            self.assertFalse(self.owner.snapshot()['spans'])
            self.assertIsNone(self.worker.timeline.pending)
            self.assertFalse(self.worker.busy)

    def test_pause_or_capture_failure_discards_pending(self):
        with patch('target_capture.threading.Thread') as thread:
            for mode in ('pause','failure','revision','disabled'):
                self.sample(1);thread.call_args.kwargs['target']()
                if mode=='pause':self.policy.return_value=None
                elif mode=='failure':self.guard.return_value=None
                elif mode=='revision':self.policy.return_value=('run',2)
                else:self.cal['enabled']=False
                self.assertFalse(self.sample(1.1))
                self.assertIsNone(self.worker.timeline.pending)
                self.assertFalse(self.worker.busy)
                self.policy.return_value=('run',1)
                self.guard.return_value=self.rgb
                self.cal['enabled']=True
            self.assertFalse(self.owner.snapshot()['spans'])

    def test_rollover_retains_worker_slot_and_rejects_old_result(self):
        with patch('target_capture.threading.Thread') as thread:
            self.sample(1)
            work=thread.call_args.kwargs['target']
            with self.assertRaises(RuntimeError):self.owner.begin('other')
            self.owner.finish(1.1)
            self.owner.begin('second')
            self.assertIsNone(self.owner.snapshot())
            self.sample(2)
            thread.assert_called_once()
            work()
            self.assertFalse(self.sample(2.1))
            self.assertIsNone(self.worker.timeline.pending)
            self.assertFalse(self.owner.snapshot()['spans'])
            self.sample(3)
            self.assertEqual(thread.call_count,2)

    def test_invalid_clocks_and_disabled_session_do_not_capture(self):
        self.clock.return_value=float('nan')
        self.wall.return_value='invalid'
        with patch('target_lifecycle.guarded_target_capture',self.guard):
            self.assertFalse(self.owner.sample(None,self.target,self.cal,{},None,
                                               self.policy,self.clock,self.wall))
        self.guard.assert_not_called()
        self.assertIsNone(self.owner.finish(2))
        self.assertEqual(self.owner.diagnostics()['rejected'],1)

    def test_opt_in_evidence_is_session_scoped_and_failure_isolated(self):
        from target_evidence import TargetEvidence
        evidence=TargetEvidence()
        self.owner.evidence=evidence
        with patch('target_capture.threading.Thread') as thread:
            self.sample(1);thread.call_args.kwargs['target']()
            self.sample(1.1)
            self.assertEqual(len(evidence.snapshot()['samples']),2)
            self.guard.return_value=None
            self.sample(2)
            self.assertEqual(len(evidence.snapshot()['samples']),2)
            self.guard.return_value=self.rgb
            with patch.object(evidence,'record',side_effect=OSError('diagnostics')):
                self.sample(3);thread.call_args.kwargs['target']()
                self.sample(3.1)
            self.assertEqual(self.owner.diagnostics()['evidence_errors'],2)
            self.assertEqual(self.owner.diagnostics()['submitted'],2)
            self.owner.finish(4)
            self.owner.begin('second')
            self.assertFalse(evidence.snapshot()['samples'])
            self.assertEqual(self.owner.diagnostics()['evidence_samples'],0)
