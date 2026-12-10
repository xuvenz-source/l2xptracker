"""Confirmed durations must not bridge gaps or conceal wrong-name overlap."""
import unittest
from target_interval_audit import compare_intervals


def span(start,end,name='Bee'):
    return dict(start=f'2026-12-10T10:00:{start:02d}',end=f'2026-12-10T10:00:{end:02d}',name=name)


class IntervalAuditTests(unittest.TestCase):
    def test_overlap_and_conflicts_partition_both_timelines(self):
        result=compare_intervals([span(1,5),span(7,9,'Ant'),span(11,13)],
                                 [span(3,8),span(10,12,'Ant')])
        self.assertEqual(result['candidate_us'],8000000)
        self.assertEqual(result['reference_us'],7000000)
        self.assertEqual(result['matching_us'],2000000)
        self.assertEqual(result['conflicting_us'],2000000)
        self.assertEqual(result['candidate_only_us'],4000000)
        self.assertEqual(result['reference_only_us'],3000000)

    def test_zero_length_and_boundary_do_not_add_time(self):
        result=compare_intervals([span(1,1),span(2,3)], [span(3,5)])
        self.assertEqual(result['candidate_intervals'],2)
        self.assertEqual(result['matching_us'],0)
        self.assertEqual(result['candidate_us'],1000000)
        self.assertEqual(result['reference_us'],2000000)

    def test_case_insensitive_identity_and_exact_microseconds(self):
        row=dict(start='2026-12-10T10:00:01.000001',end='2026-12-10T10:00:01.000003',name='Bee')
        result=compare_intervals([row],[dict(row,name='bee')])
        self.assertEqual(result['matching_us'],2)
        self.assertEqual(result['candidate_only_us'],0)

    def test_invalid_intervals_rejected(self):
        with self.assertRaises(ValueError):compare_intervals([span(1,5),span(4,6)],[])
        with self.assertRaises(ValueError):compare_intervals([],[span(5,4)])
        self.assertEqual(compare_intervals([],[])['matching_us'],0)

if __name__=='__main__':unittest.main()
