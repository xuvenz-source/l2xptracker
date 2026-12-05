"""Fresh reward cohort checks; actual shadow readers, no training."""
import unittest
from collections import Counter
import numpy as np
from chat_native import colour_mask
from paired_glyphs import _paired_packed,THRESHOLDS
from expanded_reward_shadow import _shadow_word
from bundle_06345_1536_replay import cases,run_bundle_1536
from bundle_06344_1339_replay import reward_row

class Bundle1536RewardTests(unittest.TestCase):
    def test_visual_reference_and_foreground_roundtrip(self):
        cohort=list(cases())
        self.assertEqual(Counter(p for _,p,_,_,_ in cohort),{'adena':14,'xp':5})
        self.assertEqual([(n,p,label) for n,p,label,_,_ in cohort if label is None],[(10,'adena',None)])
        self.assertEqual({n:label for n,p,label,_,_ in cohort if n in (1,4)},{1:(48,),4:(150,5)})
        for _,p,_,a,b in cohort:
            row=reward_row(p,a,b)
            for t,mask in zip(THRESHOLDS[p],(a,b)):
                np.testing.assert_array_equal(colour_mask(row,p,t)[4:-4,4:-4],mask)

    def test_report_denominators_non_currency_and_negative_controls(self):
        report=run_bundle_1536()
        self.assertEqual(report['source_rows'],19)
        self.assertEqual(report['distinct_pairs'],19)
        for mode in ('strict','expanded'):
            data=report[mode]
            self.assertEqual(data['cases'],19)
            self.assertEqual(sum(data['outcomes']['adena'].values()),14)
            self.assertEqual(sum(data['outcomes']['xp'].values()),5)
            self.assertEqual(sum(data['numeric_tokens']['adena'].values()),13)
            self.assertEqual(sum(data['numeric_tokens']['xp'].values()),10)
            self.assertEqual(data['outcomes']['adena']['correct_reject'],1)
            controls=data['synthetic_controls']
            self.assertGreater(controls['cases'],0)
            self.assertEqual(controls['outcomes'],{'correct_reject':controls['cases']})
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(_shadow_word.cache_info().currsize,0)
        self.assertEqual(run_bundle_1536(),report)
