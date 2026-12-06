"""Cross-bundle replay of the published 0.63.48 XP library."""
import unittest
from collections import Counter
import numpy as np
from bundle_06347_1441_data import xp_cases,PARTIALS,NATIVE
from chat_native import colour_mask,parts,signature
from small_reward import recognise,small_xp_library
from xp_exact17 import recognise_fallback


class Final06347XPTests(unittest.TestCase):
    def test_new_cohort_correct_or_abstain_and_previous_successes_preserved(self):
        rows=list(xp_cases())
        self.assertEqual(tuple(s for s,_,_ in rows),PARTIALS+NATIVE)
        self.assertEqual(len({d for _,_,d in rows}),10)
        recovered=Counter()
        sig=('9x6',int('32286185d00260',16))
        for source,row,_ in rows:
            with self.subTest(source=source):
                small=recognise(row,'xp')
                padded,_=recognise_fallback(row)
                self.assertIn(small,(None,(559,25)))
                self.assertIn(padded,(None,(559,25)))
                result=small or padded
                if source in NATIVE:self.assertEqual(result,(559,25))
                if source in PARTIALS:
                    mask=colour_mask(row,'xp',235)
                    a,b=parts(mask,5)[3];l,r=parts(mask[:,a:b],1)[-1]
                    self.assertEqual(signature(mask[:,a+l:a+r]),sig)
                    self.assertIn(sig,small_xp_library(235)['d:9'])
                    recovered['correct' if result else 'abstained']+=1
                print('1441 XP REPLAY:',source,small,padded)
                wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
                for bad in (np.zeros_like(row),row[:,24:],row[:,::-1],wrong):
                    self.assertIsNone(recognise(bad,'xp'))
                    self.assertIsNone(recognise_fallback(bad)[0])
        self.assertEqual(sum(recovered.values()),7)
        print('1441 XP PARTIAL RECOVERY:',dict(recovered))
