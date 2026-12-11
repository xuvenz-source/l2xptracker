"""Preserve existing Small-reader output while extending exact digit shapes."""
import unittest
from unittest.mock import patch
import small_reward
from adena_rows_06364 import cases
from adena_digits_06364_replay import all_digit_observations
from adena_full_message_06364_replay import inspect
from bone_arrow_06364_replay import cases as arrows
from bundle_06348_1457_chat import cases as early_cases
from bundle_06348_1609_chat import cases as later_cases

class Adena06364LibraryTests(unittest.TestCase):
    def setUp(self):
        small_reward.small_adena_library.cache_clear()
        self.addCleanup(small_reward.small_adena_library.cache_clear)

    def test_live_variants_have_exact_training_provenance(self):
        expected={(t,d,f'{h}x{w}:{bits}') for _,(d,h,w,lo,hi) in all_digit_observations()
                  for t,bits in ((180,lo),(195,hi))}
        actual={(t,d,bits) for t,values in small_reward.ADENA_06364_DIGITS.items()
                for d,bits in values}
        self.assertEqual(actual,expected)

    def test_complete_current_and_historical_rows_preserve_correct_amounts(self):
        rows=[('current',s,n,row) for s,n,row in cases()]
        rows.extend(('history',s,int(line.split()[3]),row)
                    for s,kind,line,row in (*early_cases(),*(c[:4] for c in later_cases()))
                    if kind=='adena')
        with patch.object(small_reward,'ADENA_06364_DIGITS',{}):
            small_reward.small_adena_library.cache_clear()
            before=[small_reward.recognise(r,'adena') for _,_,_,r in rows]
        small_reward.small_adena_library.cache_clear()
        for (cohort,s,n,row),old in zip(rows,before):
            with self.subTest(cohort=cohort,source=s):
                new=small_reward.recognise(row,'adena')
                self.assertIn(new,(None,(n,)))
                if old==(n,):self.assertEqual(new,old)
                print('06364 Small live reader',cohort,s,n,old,new)
        self.assertEqual(len(rows),34)

    def test_complete_current_masks_bind_to_independent_numeric_fields(self):
        import numpy as np
        from paired_reward_glyphs import _reward_geometry
        from adena_digits_06364_replay import FIELDS
        from adena_digits_1149 import masks
        by_id={r[0]:r for r in FIELDS}
        for s,n,row in cases():
            layout,why=_reward_geometry(row,'adena')
            self.assertIsNotNone(layout,why)
            lo,hi,spans=layout;a,b=spans[3]
            expected_lo,expected_hi=masks(by_id[s])
            np.testing.assert_array_equal(lo[:,a:b],expected_lo)
            np.testing.assert_array_equal(hi[:,a:b],expected_hi)
            result=inspect(row)
            for value,reason in result['full'].values():
                self.assertIn(value,(None,n))
            print('06364 current full cash comparison',s,n,result['context_verified'],result['full'])

    def test_new_proposal_cannot_replace_competing_existing_label(self):
        sig=('9x5',int('7463a7463370',16))
        with patch.object(small_reward,'merge_small_library',return_value={'d:6':{sig}}):
            data=small_reward.small_adena_library(180)
            self.assertIn(sig,data['d:6'])
            self.assertNotIn(sig,data.get('d:8',()))

    def test_arrow_and_clipped_rows_remain_unreadable_as_currency(self):
        for _,_,row in arrows():self.assertIsNone(small_reward.recognise(row,'adena'))
        _,_,row=next(cases());row[0,30:45]=(255,255,0)
        self.assertIsNone(small_reward.recognise(row,'adena'))

if __name__=='__main__':unittest.main()
