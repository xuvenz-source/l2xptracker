import unittest
from unittest.mock import patch
import numpy as np
from consumable_overlap_audit import exact_hypotheses, ConsumableOverlapAudit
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
