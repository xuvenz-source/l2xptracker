import unittest
from native_target_continuity import NativeTargetContinuity
from native_region_candidates import RegionCandidate
from native_region_scheduler import RegionDelivery

CTX='background_obstructed'


class NativeTargetContinuityTests(unittest.TestCase):
    def setUp(self):self.tracker=NativeTargetContinuity()

    def sample(self,token,when,name='Wolf',*,epoch=1,revision=0,generation=0,
               continuity=0,context=CTX,baseline=False,now=None):
        d=RegionDelivery('target',token,epoch,revision,token,generation,
                         when,(context,),None,baseline,continuity)
        return self.tracker.observe(RegionCandidate(d,('target',name)),
                                    when if now is None else now)

    def test_distinct_observations_confirm_without_backdating(self):
        self.assertFalse(self.sample(1,1.))
        self.assertFalse(self.sample(1,1.))
        self.assertTrue(self.sample(2,1.25))
        self.assertEqual(self.tracker.report()['confirmed_seconds'],0.)
        self.assertTrue(self.sample(3,1.5))
        self.assertEqual(self.tracker.report()['confirmed_seconds'],.25)
        self.assertEqual(self.tracker.report()['counts']['observations'],3)
        self.assertNotIn('Wolf',str(self.tracker.report()))

    def test_name_change_requires_two_fresh_observations(self):
        self.sample(1,1.);self.sample(2,1.25)
        self.assertFalse(self.sample(3,1.5,'Orc'))
        self.assertTrue(self.sample(4,1.75,'Orc'))
        self.assertEqual(self.tracker.report()['counts']['confirmed_intervals'],2)
        self.assertEqual(self.tracker.report()['confirmed_seconds'],0.)

    def test_unreadable_and_missing_break_continuity(self):
        self.sample(1,1.);self.sample(2,1.25)
        self.assertFalse(self.sample(3,1.5,None))
        self.assertFalse(self.sample(4,1.75))
        self.tracker.observe(None,1.8)
        self.assertFalse(self.sample(5,2.))
        self.assertTrue(self.sample(6,2.25))
        self.assertEqual(self.tracker.report()['confirmed_seconds'],0.)

    def test_context_revision_epoch_generation_and_local_continuity_break(self):
        for kwargs in ({'context':'focused'},{'epoch':2},{'revision':1},
                       {'generation':1},{'continuity':1},{'baseline':True}):
            with self.subTest(kwargs=kwargs):
                self.setUp();self.sample(1,1.);self.sample(2,1.25)
                self.assertFalse(self.sample(3,1.5,**kwargs))
                self.assertEqual(self.tracker.report()['confirmed_seconds'],0.)

    def test_expired_and_long_gap_never_extend(self):
        self.sample(1,1.);self.sample(2,1.25)
        self.assertFalse(self.sample(3,1.5,now=2.1))
        self.assertFalse(self.sample(4,2.2))
        self.assertFalse(self.sample(5,3.2))
        self.assertTrue(self.sample(6,3.45))
        self.assertEqual(self.tracker.report()['confirmed_seconds'],0.)

    def test_duplicate_after_interrupt_cannot_reopen(self):
        self.sample(1,1.);self.tracker.interrupt()
        self.assertFalse(self.sample(1,1.))
        self.assertFalse(self.sample(2,1.25))
        self.assertTrue(self.sample(3,1.5))

    def test_regressed_dispatch_cannot_confirm(self):
        self.sample(2,1.);self.assertFalse(self.sample(1,1.1))
        self.assertFalse(self.sample(3,1.25))
        self.assertTrue(self.sample(4,1.5))


if __name__=='__main__':unittest.main()
