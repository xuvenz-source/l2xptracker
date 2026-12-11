import unittest
from unittest.mock import patch
import numpy as np
import small_reward
import observed_adena_live as live
from adena_rows_06364 import cases
from adena_digits_06364_replay import all_digit_observations
from bone_arrow_06364_replay import cases as arrows
from bundle_06348_1457_chat import cases as early_cases
from bundle_06348_1609_chat import cases as later_cases

class ObservedAdenaLiveTests(unittest.TestCase):
    def test_provenance_and_complete_message_controls(self):
        self.assertEqual(set(live.RECORDS),{r for _,r in all_digit_observations()})
        rows=[('current',s,n,row) for s,n,row in cases()]
        rows.extend(('history',s,int(line.split()[3]),row)
                    for s,kind,line,row in (*early_cases(),*(c[:4] for c in later_cases()))
                    if kind=='adena')
        recovered=set()
        for cohort,s,n,row in rows:
            with self.subTest(cohort=cohort,source=s):
                before=small_reward.recognise(row,'adena')
                after=small_reward.recognise(row,'adena',allow_observed_adena=True)
                self.assertIn(after,(None,(n,)))
                if before==(n,):self.assertEqual(after,before)
                if before is None and after==(n,):recovered.add((cohort,s))
                print('06364 observed live fallback',cohort,s,n,before,after)
        self.assertTrue({('current',4),('current',7)}<=recovered,recovered)

    def test_clipping_item_and_invalid_geometry_abstain(self):
        for _,_,row in arrows():self.assertIsNone(live.recognise(row))
        _,_,row=next(cases());row[0,10:30]=(255,255,0)
        self.assertIsNone(live.recognise(row))
        self.assertIsNone(live.recognise(None))

    def test_prior_conflict_and_disabled_setting_never_call_fallback(self):
        row=np.zeros((18,345,3),np.uint8)
        with patch('small_reward.recognise_adena16',return_value=None),patch(
                'small_reward.recognise_mask',return_value=None),patch(
                'small_reward.recognise_small_adena_mask',side_effect=[(8,),(6,)]),patch(
                'observed_adena_live.recognise') as fallback:
            self.assertIsNone(small_reward.recognise(row,'adena',allow_observed_adena=True))
            fallback.assert_not_called()
        with patch('small_reward.recognise_adena16',return_value=None),patch(
                'small_reward.recognise_mask',return_value=None),patch(
                'small_reward.recognise_small_adena_mask',return_value=None),patch(
                'small_reward.paired_small_reward',return_value=None),patch(
                'observed_adena_live.recognise',return_value=(8,)) as fallback:
            self.assertIsNone(small_reward.recognise(row,'adena'))
            fallback.assert_not_called()
            self.assertIsNone(small_reward.recognise(row,'adena',allow_paired=False,allow_observed_adena=True))
            fallback.assert_not_called()
            self.assertEqual(small_reward.recognise(row,'adena',allow_observed_adena=True),(8,))
            fallback.assert_called_once()
        with patch('small_reward.recognise_adena16',return_value=None),patch(
                'small_reward.recognise_mask',return_value=None),patch(
                'small_reward.recognise_small_adena_mask',side_effect=[(6,),None]),patch(
                'small_reward.paired_small_reward',return_value=None),patch(
                'observed_adena_live.recognise',return_value=(8,)):
            self.assertIsNone(small_reward.recognise(row,'adena',allow_observed_adena=True))

    def test_tracker_experimental_template_path_uses_verified_fields_without_ocr(self):
        import tracker
        from chat_style import CUSTOM_COLOURS
        import experimental_tahoma
        for s,n,row in cases():
            if s not in (4,7):continue
            with patch.object(experimental_tahoma,'ENABLED',True),patch.object(
                    experimental_tahoma,'_active',True),patch(
                    'tracker.single_ocr',side_effect=AssertionError('exact cash should bypass OCR')):
                self.assertEqual(list(tracker.configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),
                                 [('template_line',f'You have earned {n} Adena.')])

if __name__=='__main__':unittest.main()
