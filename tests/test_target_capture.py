import unittest
from unittest.mock import Mock,patch
import numpy as np
from target_capture import TargetCaptureWorker

def t(s):return f'2026-12-08T07:00:{s:06.3f}'

class TargetCaptureWorkerTests(unittest.TestCase):
    def setUp(self):
        self.reader=Mock(return_value='Bloody Bee')
        self.worker=TargetCaptureWorker(reader=self.reader)
        self.rgb=np.zeros((20,100,3),np.uint8)
        self.region=dict(left=5,top=2,width=80,height=14)
        self.key=('session',1,99,7)

    def test_single_flight_and_owned_pixels_and_two_capture_confirmation(self):
        w=self.worker
        with patch('target_capture.threading.Thread') as thread:
            self.assertTrue(w.submit(self.key,t(1),1,1,self.rgb,self.region))
            self.assertFalse(w.submit(self.key,t(1.2),1.2,1.2,self.rgb,self.region))
            thread.assert_called_once()
            self.rgb[3,10]=255 # owned submission does not change
            thread.call_args.kwargs['target']()
            self.assertEqual(int(self.reader.call_args.args[0].sum()),0)
            self.assertFalse(w.drain(self.key,1.3))
            self.assertFalse(w.busy)
            self.assertTrue(w.submit(self.key,t(2),2,2,self.rgb,self.region))
            thread.call_args.kwargs['target']()
            self.assertTrue(w.drain(self.key,2.1))
            self.assertEqual(w.timeline.spans[0]['name'],'Bloody Bee')
            self.assertEqual(w.timeline.spans[0]['start'],'2026-12-08T07:00:02.000000')

    def test_changed_crop_revision_interrupt_and_expiry_reject_queued_results(self):
        w=self.worker
        with patch('target_capture.threading.Thread') as thread:
            for mode in ('changed','revision','interrupt','expired'):
                with self.subTest(mode=mode):
                    w.interrupt()
                    self.rgb.fill(0)
                    self.assertTrue(w.submit(self.key,t(1),1,1,self.rgb,self.region))
                    work=thread.call_args.kwargs['target']
                    if mode=='changed':
                        self.rgb[3,10]=255
                        self.assertFalse(w.submit(self.key,t(1.1),1.1,1.1,self.rgb,self.region))
                    elif mode=='interrupt':w.interrupt()
                    work()
                    self.assertFalse(w.drain(('other',) if mode=='revision' else self.key,4 if mode=='expired' else 1.2))
                    self.assertFalse(w.busy)
                    self.assertIsNone(w.timeline.pending)
                    self.assertFalse(w.timeline.spans)
            self.assertFalse(w.submit(self.key,t(1),1,4,self.rgb,self.region))

    def test_failed_worker_and_reader_release_slot_and_break_continuity(self):
        w=self.worker
        with patch('target_capture.threading.Thread') as thread:
            thread.return_value.start.side_effect=RuntimeError('thread start')
            self.assertFalse(w.submit(self.key,t(1),1,1,self.rgb,self.region))
            self.assertFalse(w.busy)
            thread.return_value.start.side_effect=None
            self.reader.side_effect=RuntimeError('OCR')
            self.assertTrue(w.submit(self.key,t(2),2,2,self.rgb,self.region))
            thread.call_args.kwargs['target']()
            self.assertFalse(w.drain(self.key,2.1))
            self.assertFalse(w.busy)
            self.assertFalse(w.timeline.spans)

    def test_malformed_capture_metadata_interrupts_pending_confirmation(self):
        w=self.worker
        with patch('target_capture.threading.Thread') as thread:
            self.assertTrue(w.submit(self.key,t(1),1,1,self.rgb,self.region))
            thread.call_args.kwargs['target']()
            self.assertFalse(w.drain(self.key,1.1))
            self.assertIsNotNone(w.timeline.pending)
            for stamp,start,now in [(None,2,2),('invalid',2,2),(t(2),None,2),
                                     (t(2),2,float('nan')),(t(2),True,2),
                                     (t(2),3,2),(t(2),10**400,2)]:
                self.assertFalse(w.submit(self.key,stamp,start,now,self.rgb,self.region))
                self.assertIsNone(w.timeline.pending)
            self.assertTrue(w.submit(self.key,t(3),3,3,self.rgb,self.region))
            thread.call_args.kwargs['target']()
            self.assertFalse(w.drain(self.key,3.1))
            self.assertFalse(w.timeline.spans)

    def test_invalid_drain_clock_releases_worker_and_interrupts(self):
        w=self.worker
        with patch('target_capture.threading.Thread') as thread:
            self.assertTrue(w.submit(self.key,t(1),1,1,self.rgb,self.region))
            thread.call_args.kwargs['target']()
            self.assertFalse(w.drain(self.key,None))
            self.assertFalse(w.busy)
            self.assertIsNone(w.timeline.pending)
