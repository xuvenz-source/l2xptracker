import unittest
import numpy as np
from target_pairs_1149 import FIXTURES,ANNOTATIONS,masks,training_records,index,inspect

class Target1149Tests(unittest.TestCase):
    def test_training_provenance_and_exact_pair_inventory(self):
        records=list(training_records())
        self.assertEqual(len(records),27)
        self.assertEqual({s for s,_ in records},{943,964})
        self.assertEqual({s for s,_ in records},set(ANNOTATIONS))
        self.assertTrue(any(r[0]=='ew' for _,r in records))
        before=index(False)[2];after=index(True)[2]
        self.assertGreaterEqual(sum(map(len,after.values())),sum(map(len,before.values())))
        print('1149 target distinct pairs',sum(map(len,before.values())),sum(map(len,after.values())))

    def test_source_separated_target_replay(self):
        seen=set()
        for record in FIXTURES:
            source,width,label,digest,_=record
            pair=masks(record)
            self.assertNotIn(digest,seen);seen.add(digest)
            old,new=inspect(pair),inspect(pair,expanded=True)
            self.assertIn(old['candidate'],(None,label))
            self.assertIn(new['candidate'],(None,label))
            if old['candidate'] is not None:self.assertEqual(new['candidate'],old['candidate'])
            print('1149 target replay',source,'training' if source in ANNOTATIONS else 'control',
                  old['candidate'],old['reason'],new['candidate'],new['reason'])
        self.assertEqual(len(seen),8)

    def test_clipped_blank_and_non_nested_masks_abstain(self):
        lo,hi=masks(FIXTURES[0])
        for bad in ((lo[1:],hi[1:]),(np.zeros_like(lo),np.zeros_like(hi))):
            self.assertIsNone(inspect(bad,expanded=True)['candidate'])
        changed=hi.copy();changed[0,0]=True
        self.assertEqual(inspect((lo,changed),expanded=True)['reason'],'non_nested')
