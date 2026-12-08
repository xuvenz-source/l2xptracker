import unittest
from unittest.mock import patch
from paired_glyphs import profile_index
from paired_reward_glyphs import candidate_details
from reviewed_yellow_shadow import DIGITS,numeric_index,numeric_candidate
from numeric_glyph_overlay import collect_overlay,compare_reward
from test_reviewed_06354_1716_foregrounds import cases

class ReviewedYellowShadowTests(unittest.TestCase):
    def test_fixed_records_match_validated_training_and_do_not_mutate_base(self):
        training=[(i,row,event[3]) for i,event,row,_,_ in cases() if i in (1,3,4,6)]
        original=profile_index('adena',180,9)
        saved={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in original.items()}
        overlay,report=collect_overlay(training)
        self.assertEqual(set(DIGITS),{(a['label'],a['width'],a['packed_hex'],a['sources'][0])
                                     for a in report['added']})
        self.assertEqual(numeric_index(),overlay)
        self.assertEqual(original,saved)
        label,w,bits,_=DIGITS[0]
        with self.assertRaises(TypeError):numeric_index()[w][bytes.fromhex(bits)]={'6'}
        for i,row,amount in training:
            self.assertIsNone(candidate_details(row,'adena')[0])
            self.assertEqual(numeric_candidate(row),((amount,),'candidate'))
        self.assertEqual(original,saved)

    def test_conflict_in_future_corpus_is_not_overwritten(self):
        label,w,bits,_=DIGITS[0]
        key=bytes.fromhex(bits)
        source={w:{key:{'6'}}}
        numeric_index.cache_clear()
        try:
            with patch('reviewed_yellow_shadow.profile_index',return_value=source):
                self.assertEqual(numeric_index()[w][key],{'6'})
                self.assertEqual(source,{w:{key:{'6'}}})
        finally:numeric_index.cache_clear()

    def test_shadow_matches_offline_overlay_for_all_retained_cash_rows(self):
        from test_06354_1716_numeric_controls import controls
        rows=[(i,row,event[3]) for i,event,row,_,_ in cases() if event[0]=='adena']
        overlay,_=collect_overlay([r for r in rows if r[0] in (1,3,4,6)])
        for i,row,amount in rows+list(controls()):
            with self.subTest(row=i):
                value,reason=numeric_candidate(row)
                self.assertEqual((value,reason),compare_reward(row,overlay))
                self.assertIn(value,(None,(amount,)))

    def test_shadow_counters_are_fixed_and_no_candidate_returned(self):
        import experimental_tahoma as experimental
        for expected,value,reason,outcome in (
            (None,(89,),'candidate','unconfirmed'),
            ((89,),(89,),'candidate','agree'),
            ((88,),(89,),'candidate','disagree'),
            (None,None,'number_no_common_segmentation','abstain'),
            (None,None,'private text','abstain'),
        ):
            with patch.object(experimental,'active',return_value=True),patch.object(experimental,'count') as count,patch(
                    'reviewed_yellow_shadow.numeric_candidate',return_value=(value,reason)) as reader:
                geometry=lambda:None
                self.assertIsNone(experimental.compare_reviewed_yellow_digits(None,expected,_geometry_for=geometry))
                reader.assert_called_once_with(None,_geometry_for=geometry)
                labels=[c.args[0] for c in count.call_args_list]
                self.assertIn('reviewed_yellow_digit_'+outcome,labels)
                self.assertTrue(all('private text' not in label for label in labels))
        with patch.object(experimental,'active',return_value=False),patch(
                'reviewed_yellow_shadow.numeric_candidate') as reader:
            self.assertIsNone(experimental.compare_reviewed_yellow_digits(None,None))
            reader.assert_not_called()

    def test_only_specific_baseline_abstention_schedules_shadow(self):
        import experimental_tahoma as experimental
        for kind,baseline,reason,expected_calls in (
            ('adena',None,'number_no_common_segmentation',1),
            ('adena',None,'number_ambiguous_segmentation',0),
            ('adena',None,'word_bounds',0),
            ('adena',(89,),'candidate',0),
            ('xp',None,'number_no_common_segmentation',0),
        ):
            with patch.object(experimental,'active',return_value=True),patch.object(experimental,'count'),patch(
                'paired_reward_glyphs.candidate_details',return_value=(baseline,reason)),patch(
                'expanded_reward_shadow.candidate_details',return_value=(None,'word_bounds')),patch.object(
                experimental,'compare_reviewed_yellow_digits') as shadow:
                experimental.compare_paired_reward(None,kind,None)
                self.assertEqual(shadow.call_count,expected_calls)
                if expected_calls:self.assertTrue(callable(shadow.call_args.kwargs['_geometry_for']))
