"""Additional source-separated target variants with preserved earlier controls."""
import unittest
import numpy as np
from target_pairs_1149 import FIXTURES,masks,inspect,index as previous_index
from target_pairs_1149_followup import TRAINING,DELTAS,variant,observations,index

class TargetFollowup1149Tests(unittest.TestCase):
    def test_exact_sources_and_pair_inventory(self):
        rows=list(observations())
        self.assertEqual(len(rows),24)
        self.assertEqual({i for i,_ in rows},{966,968})
        self.assertFalse({i for i,_ in rows}&{971,972,969,970})
        before=sum(map(len,previous_index(True)[2].values()))
        after=sum(map(len,index()[2].values()))
        self.assertGreater(after,before)
        print('1149 target followup inventory',before,after)

    def test_all_earlier_and_additional_controls(self):
        cases=[(r[0],r[2],masks(r),'earlier') for r in FIXTURES]
        cases.extend((i,'Kadif Werewolf',variant(i),'training' if i in TRAINING else 'control')
                     for i in DELTAS)
        for source,truth,pair,cohort in cases:
            old=inspect(pair,expanded=True)
            new=inspect(pair,followup=True)
            self.assertIn(old['candidate'],(None,truth))
            self.assertIn(new['candidate'],(None,truth))
            if old['candidate'] is not None:self.assertEqual(new['candidate'],old['candidate'])
            print('1149 target followup',source,cohort,old['candidate'],new['candidate'],new['reason'])
        self.assertEqual(len(cases),12)
        self.assertIsNone(inspect((np.zeros_like(cases[0][2][0]),np.zeros_like(cases[0][2][1])),followup=True)['candidate'])
