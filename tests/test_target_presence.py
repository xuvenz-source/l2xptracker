import unittest
from unittest.mock import patch
import numpy as np
from target_presence import TargetPresenceProfile,replay_presence


def r(x,y,w,h):return dict(left=x,top=y,width=w,height=h)


class TargetPresenceTests(unittest.TestCase):
    def setUp(self):
        self.name=r(5,5,40,12)
        self.anchors=[r(0,0,4,4),r(50,20,5,5)]
        self.p=TargetPresenceProfile(60,30,self.name,self.anchors)
        self.present=np.zeros((30,60,3),np.uint8)
        self.absent=self.present.copy()
        self.present[:4,:4]=23;self.present[20:25,50:55]=100
        self.absent[:4,:4]=6;self.absent[20:25,50:55]=7

    def test_two_anchor_joint_match_and_variable_name(self):
        self.p.learn(self.present,'target')
        self.p.learn(self.absent,'no_target')
        changed=self.present.copy();changed[5:17,5:45]=255
        self.assertEqual(self.p.classify(changed),'target')
        self.assertEqual(self.p.classify(self.absent),'no_target')
        changed[20:25,50:55]=7
        self.assertEqual(self.p.classify(changed),'unknown')
        self.assertEqual(self.p.classify(changed[:29]),'unknown')

    def test_conflicting_signature_never_wins_by_majority(self):
        for _ in range(5):self.p.learn(self.present,'target')
        self.p.learn(self.present,'no_target')
        self.assertEqual(self.p.classify(self.present),'unknown')
        self.assertEqual(self.p.summary()['conflicts'],1)

    def test_saturation_fails_closed(self):
        with patch('target_presence.MAX_SIGNATURES',1):
            self.assertTrue(self.p.learn(self.present,'target'))
            self.assertFalse(self.p.learn(self.absent,'no_target'))
        self.assertTrue(self.p.saturated)
        self.assertEqual(self.p.classify(self.present),'unknown')

    def test_reject_invalid_geometry_and_unknown_training_label(self):
        for anchors in ([r(5,5,4,4),self.anchors[1]],
                        [r(0,0,4,4),r(1,1,4,4)], [r(59,0,4,4),self.anchors[1]]):
            with self.assertRaises(ValueError):
                TargetPresenceProfile(60,30,self.name,anchors)
        with self.assertRaises(ValueError):self.p.learn(self.present,'unreadable')

    def test_independent_replay_measures_wrong_and_abstained_states(self):
        train=[('A:1',self.present,'target'),('A:2',self.absent,'no_target')]
        test=[('B:1',self.present,'target'),('B:2',self.present,'no_target'),
              ('B:3',self.absent,'no_target'),('B:4',self.absent,'unreadable'),
              ('B:5',np.zeros_like(self.present),'target')]
        result=replay_presence(self.p,train,test)
        self.assertEqual(result['counts'],dict(target_correct=1,no_target_wrong=1,
            no_target_correct=1,unreadable_false_classification=1,target_abstained=1))
        p=TargetPresenceProfile(60,30,self.name,self.anchors)
        with self.assertRaises(ValueError):replay_presence(p,train,[train[0]])
