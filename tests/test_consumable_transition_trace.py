import unittest
from unittest.mock import patch
import numpy as np
from consumable_transition_trace import (ConsumableTransitionTrace,row_identities,
    overlap_scores,PER_REASON,MIN_INTERVAL)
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

    def test_exceptions_do_not_escape(self):
        old,new,rgb=fixture()
        trace=ConsumableTransitionTrace()
        with patch('consumable_transition_trace.row_group',side_effect=ValueError('invalid row')):
            trace.observe(old,new,rgb,CUSTOM_COLOURS,0,0,1.)
        self.assertEqual(trace.report()['counts']['audit_errors'],1)


if __name__=='__main__':unittest.main()
