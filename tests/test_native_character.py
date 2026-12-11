import unittest
from unittest.mock import Mock,patch
import numpy as np
from native_character import character_reader,CharacterCandidateContinuity
from native_region_candidates import RegionCandidate,candidate_readers
from native_region_scheduler import RegionDelivery
from window_focus import Target

FRAME=dict(left=10,top=20,width=160,height=80)
NAME=dict(left=20,top=24,width=60,height=12)
BARS={'hp':dict(left=4,top=25,width=100,height=10),
      'mp':dict(left=4,top=40,width=100,height=10)}
CTX='background_obstructed'


class NativeCharacterTests(unittest.TestCase):
    def test_calibrated_name_crop_uses_frame_relative_coordinates(self):
        read=character_reader(FRAME,NAME)
        rgb=np.zeros((80,160,3),np.uint8);rgb[4:16,10:70]=7
        with patch('native_character.target_name_mask_details',return_value=(None,'test')) as masks,patch(
                'native_character.analyze',return_value=dict(candidate='Knight',reason='candidate')):
            self.assertEqual(read({'player':rgb}),'Knight')
        self.assertEqual(masks.call_args.args[0].shape,(12,60,3))
        self.assertTrue((masks.call_args.args[0]==7).all())
        self.assertIsNone(character_reader(FRAME,dict(NAME,left=0)))

    def test_only_exact_candidate_with_character_grammar(self):
        read=character_reader(FRAME,NAME)
        rgb=np.zeros((80,160,3),np.uint8)
        for result in (dict(candidate='Orc Warrior',reason='candidate'),
                       dict(candidate='Knight',reason='ambiguous')):
            with patch('native_character.analyze',return_value=result):
                self.assertIsNone(read({'player':rgb}))

    def test_calibration_enables_character_group_only_with_matching_frame(self):
        target=Target(7,42,'Game',800,600,'Class')
        status=dict(binding=['Game','Class',800,600],vitals=dict(frame=FRAME,bars=BARS),
                    name_region=NAME)
        self.assertEqual(set(candidate_readers(target,{'player':FRAME},status,{})),
                         {'character','vitals'})
        self.assertEqual(candidate_readers(target,{'player':dict(FRAME,left=11)},status,{}),{})

    def setUp(self):self.c=CharacterCandidateContinuity()

    def sample(self,token,when,name='Knight',continuity=0):
        d=RegionDelivery('character',token,1,0,token,0,when,(CTX,),None,False,continuity)
        self.c.observe(RegionCandidate(d,(name,)),token,when)

    def test_distinct_votes_with_normal_expiry_between_reads(self):
        self.sample(1,1.)
        self.c.observe(None,1,1.6)
        self.sample(2,2.)
        self.assertTrue(self.c.confirmed)
        self.assertEqual(self.c.report()['counts']['confirmed_runs'],1)
        self.assertNotIn('Knight',str(self.c.report()))

    def test_new_abstention_or_continuity_break_requires_fresh_votes(self):
        self.sample(1,1.)
        self.c.observe(None,2,2.)
        self.sample(3,3.)
        self.assertFalse(self.c.confirmed)
        self.sample(4,4.,continuity=1)
        self.assertFalse(self.c.confirmed)
        self.sample(5,5.,continuity=1)
        self.assertTrue(self.c.confirmed)

    def test_missing_scheduler_token_and_long_gap_break_confirmation(self):
        self.sample(1,1.)
        self.c.observe(None,None,1.1)
        self.sample(2,2.)
        self.assertFalse(self.c.confirmed)
        self.sample(3,5.)
        self.assertFalse(self.c.confirmed)
        self.sample(4,6.)
        self.assertTrue(self.c.confirmed)


if __name__=='__main__':unittest.main()
