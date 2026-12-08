import unittest
from unittest.mock import Mock
from target_scheduler import TargetSchedule


class TargetSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.owner=Mock()
        self.owner.worker.busy=False
        self.schedule=TargetSchedule(self.owner,.5)
        self.sample=Mock()

    def poll(self,t,key='session'):
        return self.schedule.poll(key,t,self.sample)

    def test_rate_limit_and_no_catchup(self):
        self.assertTrue(self.poll(1))
        for i in range(1,50):self.assertFalse(self.poll(1+i/100))
        self.assertTrue(self.poll(1.5))
        self.assertTrue(self.poll(8))
        self.assertFalse(self.poll(8.1))
        self.assertEqual(self.sample.call_count,3)
        self.assertEqual(self.schedule.diagnostics()['dispatched'],3)
        self.assertEqual(self.owner.interrupt.call_count,2)

    def test_ineligible_and_revision_changes_break_continuity(self):
        self.poll(1)
        self.assertFalse(self.poll(1.1,None))
        self.assertFalse(self.poll(1.2,None))
        self.assertFalse(self.poll(1.3,'session'))
        self.assertFalse(self.poll(1.4,'changed'))
        self.assertTrue(self.poll(1.5,'changed'))
        self.assertEqual(self.sample.call_count,2)
        self.assertEqual(self.owner.interrupt.call_count,4)

    def test_explicit_pause_before_due_and_worker_drain(self):
        self.poll(1)
        self.schedule.interrupt(1.1)
        self.owner.worker.busy=True
        self.assertFalse(self.poll(1.2,None))
        self.owner.worker.busy=False
        self.assertFalse(self.poll(1.3))
        self.assertTrue(self.poll(1.5))
        self.assertEqual(self.sample.call_count,2)

    def test_clock_and_sample_failures(self):
        self.poll(1)
        self.assertFalse(self.poll(.9))
        self.assertFalse(self.poll(float('nan')))
        self.assertFalse(self.poll(True))
        self.sample.side_effect=RuntimeError('native grab failed')
        self.assertFalse(self.poll(2))
        self.assertEqual(self.schedule.diagnostics()['sample_errors'],1)
        self.assertEqual(self.schedule.diagnostics()['invalid_clock'],3)
        self.sample.side_effect=None
        self.assertFalse(self.poll(2.1))
        self.assertTrue(self.poll(3))

    def test_explicit_interval_validation(self):
        for interval in (0,-1,2.5,3,float('inf'),True,None,10**400):
            with self.subTest(interval=interval),self.assertRaises(ValueError):
                TargetSchedule(self.owner,interval)

    def test_revision_churn_cannot_bypass_dispatch_budget(self):
        self.poll(1)
        for i in range(1,50):
            self.assertFalse(self.poll(1+i/100,str(i)))
        self.assertEqual(self.sample.call_count,1)
        self.assertTrue(self.poll(1.5,'final'))
