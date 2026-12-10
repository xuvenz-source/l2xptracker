import unittest
from unittest.mock import patch
import numpy as np
from consumable_overlap_audit import exact_hypotheses, ConsumableOverlapAudit, anchored_consumable_shift, consumable_tail_period
from tracker import overlap


def row(kind):
    out = np.zeros((4, 32), dtype=bool)
    out[:, kind*8:(kind+1)*8] = True
    return out


def burst():
    a, b, shot = (row(i) for i in range(3))
    return np.array([a, b] + [shot]*30), np.array([b] + [shot]*31)


class ConsumableOverlapTests(unittest.TestCase):
    def test_real_live_near_tie_hides_observable_exact_shift(self):
        old, new = burst()
        self.assertEqual(overlap(old, new), 0)
        self.assertEqual(exact_hypotheses(old, new), ((1, 1),))

    @patch('consumable_overlap_audit.row_group',return_value=('consumable',))
    def test_anchored_repeated_use_is_recovered(self,group):
        old,new=burst()
        rgb=np.zeros((*new.shape,3),dtype=np.uint8)
        self.assertEqual(anchored_consumable_shift(old,new,rgb,{},overlap(old,new)),1)

    def test_damage_following_use_is_queued_even_when_never_bottom(self):
        from capture_continuity import SweepCaptureBuffer
        from chat_style import CUSTOM_COLOURS
        a,shot,damage,other_damage=(row(i) for i in range(4))
        old=np.array([shot,damage]*32)
        old[8]=a
        new=np.array([*old[2:],shot,other_damage])
        rgb=np.zeros((*new.shape,3),np.uint8)
        for i,mask in enumerate(new):
            rgb[i][mask]=(0,170,255) if np.array_equal(mask,shot) else (176,155,121)
        self.assertEqual(overlap(old,new),0)
        hypotheses=exact_hypotheses(old,new)
        self.assertEqual(hypotheses[0],(2,1))
        self.assertTrue(all(shift>2 and anchors==0 for shift,anchors in hypotheses[1:]))
        shift=anchored_consumable_shift(old,new,rgb,CUSTOM_COLOURS,0)
        self.assertEqual(shift,2)
        self.assertEqual(anchored_consumable_shift(old,new,rgb,CUSTOM_COLOURS,1),2)
        self.assertEqual(anchored_consumable_shift(old,new,rgb,CUSTOM_COLOURS,2),2)
        buffer=SweepCaptureBuffer()
        jobs=buffer.observe('next',.05,rgb,old,new,shift,CUSTOM_COLOURS,True)
        self.assertEqual(len(jobs),1)
        np.testing.assert_array_equal(jobs[0][1],rgb[-2:])
        self.assertEqual(anchored_consumable_shift(new,new,rgb,CUSTOM_COLOURS,0),0)

    def test_alternating_enable_and_use_burst(self):
        from chat_style import CUSTOM_COLOURS
        anchor,shot,enabled=(row(i) for i in range(3))
        old=np.array([shot,enabled]*16);old[8]=anchor
        new=np.array([*old[2:],shot,enabled])
        rgb=np.zeros((*new.shape,3),np.uint8)
        for i,mask in enumerate(new):
            rgb[i][mask]=(0,170,255) if np.array_equal(mask,shot) else (176,155,121)
        self.assertEqual(consumable_tail_period(new,rgb,CUSTOM_COLOURS),2)
        self.assertEqual(overlap(old,new),0)
        self.assertEqual(anchored_consumable_shift(old,new,rgb,CUSTOM_COLOURS,0),2)
        audit=ConsumableOverlapAudit()
        audit.observe(old,new,rgb,CUSTOM_COLOURS,0,False,0.,effective_shift=2)
        report=audit.report()
        self.assertEqual(report['alternating_tail_samples'],1)
        self.assertEqual(report['anchored_corrections'],1)
        self.assertEqual(report['additional_queued_row_candidates'],2)

    @patch('consumable_overlap_audit.row_group',return_value=('consumable',))
    def test_stationary_or_unanchored_pattern_never_invents_uses(self,group):
        old=np.array([row(1),row(2)]*8)
        rgb=np.zeros((*old.shape,3),np.uint8)
        self.assertEqual(anchored_consumable_shift(old,old,rgb,{},0),0)
        changed=np.array([*old[1:],row(1)])
        self.assertEqual(anchored_consumable_shift(old,changed,rgb,{},0),0)

    def test_identical_repeated_frame_is_ambiguous(self):
        old = np.array([row(2)]*8)
        self.assertEqual(overlap(old, old), 0)
        self.assertEqual(exact_hypotheses(old, old), tuple((i, 0) for i in range(7)))

    def test_distinct_anchors_preserve_two_row_displacement(self):
        a, b, c, shot = (row(i) for i in range(4))
        old = np.array([shot, shot, a, b, c, shot])
        new = np.array([a, b, c, shot, shot, shot])
        self.assertEqual(exact_hypotheses(old, new), ((2, 3),))

    def test_blank_and_sparse_frames_have_no_hypothesis(self):
        old = np.zeros((8, 4, 32), dtype=bool)
        self.assertEqual(exact_hypotheses(old, old), ())
        old[-1] = row(2)
        self.assertEqual(exact_hypotheses(old, old), ())

    def test_wrong_shape_type_and_budget_abstain(self):
        old, new = burst()
        self.assertEqual(exact_hypotheses(old, new[:-1]), ())
        self.assertEqual(exact_hypotheses(old.astype(int), new), ())
        big = np.ones((65, 4, 32), dtype=bool)
        self.assertEqual(exact_hypotheses(big, big), ())

    @patch('consumable_overlap_audit.row_group', return_value=('consumable',))
    def test_shadow_disagreement_does_not_estimate_missed_uses(self, group):
        old, new = burst()
        audit = ConsumableOverlapAudit()
        rgb = np.zeros((*new.shape, 3), dtype=np.uint8)
        audit.observe(old, new, rgb, {}, overlap(old, new), False, 0.)
        report = audit.report()
        self.assertEqual(report['anchored_positive_live_zero'], 1)
        self.assertEqual(report['live_incoming_rows_on_repeated_tail'], 0)
        self.assertNotIn('missed_uses', report)

    @patch('consumable_overlap_audit.row_group', return_value=('consumable',))
    def test_stationary_sampling_and_detached_report(self, group):
        old = np.array([row(2)]*8)
        rgb = np.zeros((*old.shape, 3), dtype=np.uint8)
        audit = ConsumableOverlapAudit()
        for now in (0., .05, .10, .25):
            audit.observe(old, old, rgb, {}, 0, True, now)
        report = audit.report()
        self.assertEqual(report['sampled_frames'], 2)
        self.assertEqual(report['zero_and_positive_exact'], 2)
        self.assertEqual(report['anchored_disagreement'], 0)
        report['sampled_frames'] = 99
        self.assertEqual(audit.report()['sampled_frames'], 2)

    @patch('consumable_overlap_audit.row_group', return_value=('item',))
    def test_non_consumable_tail_excluded(self, group):
        old, new = burst()
        audit = ConsumableOverlapAudit()
        audit.observe(old, new, np.zeros((*new.shape, 3), dtype=np.uint8), {}, 0, False, 0.)
        self.assertEqual(audit.report()['sampled_frames'], 1)
        self.assertEqual(audit.report()['repeated_consumable_tail_samples'], 0)

    @patch('consumable_overlap_audit.row_group', side_effect=ValueError('failure'))
    def test_failure_is_counted_and_never_raised(self, group):
        old, new = burst()
        audit = ConsumableOverlapAudit()
        audit.observe(old, new, np.zeros((*new.shape, 3), dtype=np.uint8), {}, 0, False, 0.)
        self.assertEqual(audit.report()['audit_errors'], 1)


if __name__ == '__main__':
    unittest.main()
