import unittest
from unittest.mock import patch
import numpy as np
from consumable_transition_trace import (ConsumableTransitionTrace,row_identities,
    overlap_scores,left_edge_probe,PER_REASON,MIN_INTERVAL)
from chat_style import CUSTOM_COLOURS


def fixture():
    a,b,c,shot,damage=(np.zeros((8,40),dtype=bool) for _ in range(5))
    for i,mask in enumerate((a,b,c,shot,damage)):mask[:,i*8:(i+1)*8]=True
    old=np.array([a,b,c,shot,damage,shot])
    new=np.array([c,shot,damage,shot,shot,damage])
    rgb=np.zeros((*new.shape,3),dtype=np.uint8)
    for i,mask in enumerate(new):
        rgb[i][mask]=(0,170,255) if np.array_equal(mask,shot) else (176,155,121)
    return old,new,rgb


class TransitionTraceTests(unittest.TestCase):
    def test_pair_local_row_identities_and_scores(self):
        old,new,_=fixture()
        self.assertEqual(row_identities(old,new),([0,1,2,3,4,3],[2,3,4,3,3,4]))
        scores={r['shift']:r for r in overlap_scores(old,new)}
        self.assertEqual(scores[2],dict(shift=2,active_rows=4,score=1.,passing_fraction=1.))
        self.assertLess(scores[0]['score'],1.)

    def test_corrected_nonbottom_use_has_replayable_metadata(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        trace.observe(old,new,rgb,CUSTOM_COLOURS,1,2,1.,.033)
        sample=trace.report()['samples']['corrected'][0]
        self.assertEqual(sample['new_groups'][-2:],[['consumable'],['other']])
        self.assertEqual((sample['live_shift'],sample['effective_shift'],sample['interval_ms']),(1,2,33.))
        self.assertEqual(sample['old_ids'][2:],sample['new_ids'][:4])
        self.assertNotIn('rgb',sample)
        sample['new_ids'][0]=999
        self.assertNotEqual(trace.report()['samples']['corrected'][0]['new_ids'][0],999)

    def test_rate_limits_by_reason_and_bounds_history(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,0.)
        trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,.1)
        trace.observe(old,new,rgb,CUSTOM_COLOURS,None,None,.1)
        self.assertEqual(trace.report()['counts']['changed_zero'],1)
        self.assertEqual(trace.report()['counts']['no_overlap'],1)
        for i in range(1,PER_REASON+4):
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,i*MIN_INTERVAL,.04)
        self.assertEqual(len(trace.report()['samples']['changed_zero']),PER_REASON)
        self.assertEqual(trace.report()['counts']['changed_zero'],PER_REASON+4)

    def test_stationary_oversized_or_nonconsumable_pairs_do_not_sample(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        trace.observe(new,new,rgb,CUSTOM_COLOURS,0,0,1.)
        trace.observe(np.tile(old,(4,1,1)),np.tile(new,(4,1,1)),
                      np.tile(rgb,(4,1,1,1)),CUSTOM_COLOURS,0,0,2.)
        with patch('consumable_transition_trace.row_group',return_value=('other',)):
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,3.)
        self.assertFalse(any(trace.report()['counts'].values()))

    def test_ineligible_probe_does_not_consume_full_sample_slot(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        with patch('consumable_transition_trace.row_group',return_value=('other',)) as classify:
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,1.)
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,1.1)
            self.assertEqual(classify.call_count,len(rgb))
        trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,1.5)
        trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,2.)
        report=trace.report()
        self.assertEqual(report['schema'],3)
        self.assertEqual(report['counts']['changed_zero'],1)
        self.assertEqual(report['eligibility_probes'],dict(attempted=2,unchanged_mask=0,
            no_exclusive_consumable=1,no_incoming_consumable=0,retained=1))
        trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,3.5)
        self.assertEqual(trace.report()['counts']['changed_zero'],2)

    def test_positive_shift_without_incoming_use_remains_ineligible(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        trace.observe(old,new,rgb,CUSTOM_COLOURS,1,1,1.)
        report=trace.report()
        self.assertEqual(report['counts']['positive_with_consumable'],0)
        self.assertEqual(report['eligibility_probes']['no_incoming_consumable'],1)
        trace.observe(old,new,rgb,CUSTOM_COLOURS,2,2,1.5)
        self.assertEqual(trace.report()['counts']['positive_with_consumable'],1)

    def test_edge_probe_is_shadow_only_and_recovers_exact_anchor_in_fixture(self):
        old,new,rgb=fixture()
        a=np.zeros((6,8,140),dtype=bool);b=a.copy()
        a[:,:,20:60]=old;b[:,:,20:60]=new
        # Stationary control differs by physical screen row, not message.
        for i in range(6):a[i,:,i:i+5]=True;b[i,:,i:i+5]=True
        original_a=a.copy();original_b=b.copy()
        probe=left_edge_probe(a,b)
        self.assertEqual(probe['trimmed_left_pixels'],20)
        self.assertEqual(probe['old_removed_populations'],[40]*6)
        self.assertIn([2,1],probe['exact_candidates'])
        self.assertEqual(next(x for x in probe['candidates'] if x['shift']==2)['score'],1.)
        self.assertTrue(np.array_equal(a,original_a))
        self.assertTrue(np.array_equal(b,original_b))
        self.assertIsNone(left_edge_probe(old,new))

    def test_exceptions_do_not_escape(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        with patch('consumable_transition_trace.row_group',side_effect=ValueError('invalid row')):
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,1.)
        self.assertEqual(trace.report()['counts']['audit_errors'],1)


if __name__=='__main__':unittest.main()
