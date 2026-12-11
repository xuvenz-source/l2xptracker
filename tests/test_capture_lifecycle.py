import unittest
from unittest.mock import Mock
import numpy as np
from capture_lifecycle import CaptureLifecycle,MAX_STARTS
from window_capture import RegionFrame


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.now=0.
        self.available=Mock(return_value=object())
        self.factory=Mock(side_effect=lambda *a,**k:self.source())
        self.manager=CaptureLifecycle(Mock(),Mock(),{'chat':dict(left=0,top=0,width=2,height=2)},
                                      factory=self.factory,available=self.available,clock=lambda:self.now)

    def source(self):
        s=Mock();s.buffer.closed=False
        s.buffer.report.return_value={'accepted':1,'closed':True}
        s.read.return_value=RegionFrame(1,self.now,1,{'chat':np.ones((2,2,3),np.uint8)})
        return s

    def test_single_owner_and_duplicate_poll(self):
        self.assertEqual(self.manager.poll().status,'frame')
        self.assertEqual(self.manager.poll().status,'no_new_frame')
        self.factory.assert_called_once()
        s=self.manager.source
        self.manager.close()
        s.stop.assert_called_once_with()
        self.assertEqual(self.manager.poll().status,'closed')

    def test_unavailable_and_recovery(self):
        self.assertEqual(self.manager.poll().epoch,1)
        s=self.manager.source
        self.available.return_value=None
        self.assertEqual(self.manager.poll().status,'window_unavailable')
        s.stop.assert_called_once_with()
        self.available.return_value=object()
        self.assertEqual(self.manager.poll().status,'retry_wait')
        self.now=1.1
        result=self.manager.poll()
        self.assertEqual((result.status,result.epoch,result.batch.sequence),('frame',2,1))
        self.manager.close()
        self.assertEqual(self.manager.report()['source']['accepted'],2)

    def test_stall_and_source_close(self):
        self.manager.poll()
        self.now=2.1
        self.assertEqual(self.manager.poll().status,'stalled')
        self.now=3.2;self.manager.poll()
        self.manager.source.buffer.closed=True
        self.assertEqual(self.manager.poll().status,'source_closed')

    def test_failed_stop_blocks_new_sources(self):
        self.manager.poll()
        self.manager.source.stop.side_effect=RuntimeError()
        self.assertEqual(self.manager.poll(paused=True).status,'stop_failed')
        self.now=10.
        self.assertEqual(self.manager.poll().status,'stop_failed')
        self.factory.assert_called_once()
        with self.assertRaises(RuntimeError):self.manager.close()

    def test_failed_start_is_terminal_even_with_cleanup(self):
        s=self.source();s.start.side_effect=RuntimeError()
        self.factory.side_effect=None;self.factory.return_value=s
        self.assertEqual(self.manager.poll().status,'start_failed')
        s.stop.assert_called_once_with()
        self.now=10.
        self.assertEqual(self.manager.poll().status,'start_failed')
        self.factory.assert_called_once()

    def test_deliberate_pauses_do_not_consume_fault_budget(self):
        for _ in range(MAX_STARTS+3):
            self.assertEqual(self.manager.poll().status,'frame')
            self.assertEqual(self.manager.poll(paused=True).status,'paused')
            self.now+=1.1
        self.assertEqual(self.manager.poll().status,'frame')
        self.assertEqual(self.manager.faults,0)

    def test_fault_budget_still_bounded(self):
        for _ in range(MAX_STARTS):
            self.assertEqual(self.manager.poll().status,'frame')
            self.manager.source.buffer.closed=True
            self.assertEqual(self.manager.poll().status,'source_closed')
            self.now+=1.1
        self.assertEqual(self.manager.poll().status,'retry_exhausted')
        self.assertEqual(self.factory.call_count,MAX_STARTS)

    def test_stable_fresh_frames_restore_fault_budget(self):
        self.manager.poll()
        self.manager.source.buffer.closed=True
        self.manager.poll()
        self.now=1.1
        self.manager.poll()
        self.assertEqual(self.manager.faults,1)
        for seq in range(2,125):
            self.now+=.25
            self.manager.source.read.return_value=RegionFrame(seq,self.now,seq,{'chat':np.ones((2,2,3),np.uint8)})
            self.assertEqual(self.manager.poll().status,'frame')
        self.assertEqual(self.manager.faults,0)
        self.assertEqual(self.manager.report()['lifecycle']['counts']['fault_budget_resets'],1)

    def test_invalid_geometry_never_opens_source(self):
        self.available.return_value=None
        self.assertEqual(self.manager.poll().status,'window_unavailable')
        self.factory.assert_not_called()


if __name__=='__main__':unittest.main()
