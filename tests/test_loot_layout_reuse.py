"""Per-row strict geometry reuse retains independent verification decisions."""
import unittest
from unittest.mock import patch
import numpy as np
import shared_item as item
from yellow_stack_06346_data import cases as earlier
from yellow_stack_06346_1106_data import cases as latest


def evaluate(row,reads,layout=None):
    candidate,reason=item.item_candidate_details(row,'adena')
    args={} if layout is None else dict(_layout_for=layout)
    strict,number=item.strict_stack_checks(row,'adena',candidate,**args)
    singular=item.strict_item_candidate(row,'adena',candidate,**args)
    why=item.strict_failure_reason(row,'adena',candidate,**args)
    partial=item.partial_item_fields(row,'adena',**args)
    paired=item.paired_personal_stack_details(row,'adena',**args)
    reader=item.yellow_stack_reader(row,**args)
    recovered=item.recover_strict_yellow_stack(row,reads,candidate,strict,_paired_for=reader)
    hint=item.strict_yellow_review_hint(row,reads,_paired_for=reader)
    return candidate,reason,strict,number,singular,why,partial,paired,recovered,hint


class LootLayoutReuseTests(unittest.TestCase):
    def test_recorded_and_invalid_rows_preserve_all_decisions(self):
        rows=[(row,reads) for _,_,row,reads in earlier()]
        rows.extend((row,reads) for _,_,row,reads,_ in latest())
        before=after=0
        for row,reads in rows:
            for image in (row,np.zeros_like(row),row[:,::-1]):
                with patch('shared_item._aligned_item_layout',wraps=item._aligned_item_layout) as build:
                    expected=evaluate(image,reads);before+=build.call_count
                with patch('shared_item._aligned_item_layout',wraps=item._aligned_item_layout) as build:
                    reader=item.item_layout_reader(image,'adena')
                    build.assert_not_called()
                    self.assertEqual(evaluate(image,reads,reader),expected)
                    self.assertLessEqual(build.call_count,1)
                    after+=build.call_count
        self.assertLess(after,before)
        print('STRICT LOOT LAYOUT BUILDS:',before,'->',after)

    def test_abstention_cached_exception_retried_and_no_cross_row_reuse(self):
        with patch('shared_item._aligned_item_layout',side_effect=[RuntimeError('transient'),None,None]) as build:
            reader=item.item_layout_reader(None,'adena')
            with self.assertRaises(RuntimeError):reader()
            self.assertIsNone(reader());self.assertIsNone(reader())
            self.assertEqual(build.call_count,2)
            self.assertIsNone(item.item_layout_reader(None,'adena')())
            self.assertEqual(build.call_count,3)

    def test_cached_geometry_does_not_cache_or_authorize_a_different_claim(self):
        row=next(row for source,_,row,_,_ in latest() if source==4)
        reader=item.item_layout_reader(row,'adena')
        candidate,reason=item.item_candidate_details(row,'adena')
        self.assertIsNotNone(candidate)
        self.assertEqual(item.strict_stack_checks(row,'adena',candidate,_layout_for=reader),
                         item.strict_stack_checks(row,'adena',candidate))
        wrong=('You have obtained 4 Iron Ore.',('explicit',('You','Iron Ore',4)))
        self.assertEqual(item.strict_stack_checks(row,'adena',wrong,_layout_for=reader),(None,None))
