"""Exact XP fallback parity and invocation-local mask reuse."""
import unittest
from unittest.mock import patch
import numpy as np
import xp_exact17 as exact
from bundle_06346_1106_data import xp_cases as new
from snapshot_06346_1005_data import xp_cases,earlier_xp_cases
from test_chat_native import samples


def original(row):
    for suffix,reader in (('exact17',exact.recognise),('exact_padded',exact.recognise_padded),
                          ('exact_descender_edge',exact.recognise_descender_edge)):
        result=reader(row)
        if result is not None:return result,suffix
    return None,None


class ExactXPFallbackMaskTests(unittest.TestCase):
    def test_recorded_and_invalid_rows_keep_decisions_and_reader_labels(self):
        rows=[row for _,row in xp_cases()]
        rows.extend(row for _,row in earlier_xp_cases())
        rows.extend(row for _,row,_ in new())
        rows.extend(row for _,kind,_,_,row in samples() if kind=='xp')
        before=after=0
        for row in rows:
            damaged=row.copy();damaged[0,0]=(255,0,255)
            for image in (row,damaged,row[:,::-1],row[:,24:],np.zeros_like(row)):
                with patch('xp_exact17.colour_mask',wraps=exact.colour_mask) as build:
                    expected=original(image);before+=build.call_count
                with patch('xp_exact17.colour_mask',wraps=exact.colour_mask) as build:
                    self.assertEqual(exact.recognise_fallback(image),expected)
                    after+=build.call_count
                    self.assertLessEqual(build.call_count,2)
                    self.assertEqual(len({c.args[2] for c in build.call_args_list}),build.call_count)
        self.assertLess(after,before)
        print('EXACT XP FALLBACK MASK BUILDS:',before,'->',after)

    def test_failed_17px_fallback_builds_two_masks_instead_of_six(self):
        row=np.zeros((17,345,3),np.uint8)
        with patch('xp_exact17.colour_mask',wraps=exact.colour_mask) as build:
            self.assertEqual(original(row),(None,None))
            self.assertEqual(build.call_count,6)
        with patch('xp_exact17.colour_mask',wraps=exact.colour_mask) as build:
            self.assertEqual(exact.recognise_fallback(row),(None,None))
            self.assertEqual(build.call_count,2)
            self.assertEqual(exact.recognise_fallback(row),(None,None))
            self.assertEqual(build.call_count,4) # no reuse between captures

    def test_invalid_shape_does_not_allocate_masks(self):
        for row in (None,np.zeros((17,345),np.uint8),np.zeros((41,345,3),np.uint8)):
            with patch('xp_exact17.colour_mask',side_effect=AssertionError('unsupported geometry')):
                self.assertEqual(exact.recognise_fallback(row),(None,None))

    def test_pipeline_preserves_reader_priority_and_counter(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        row=next(row for n,row,_ in new() if n==1)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('exact fallback should bypass OCR')),patch('experimental_tahoma.count') as count:
            outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(outcomes),1)
        self.assertEqual(outcomes[0][0],'template_line')
        self.assertEqual(parse(outcomes[0][1]),parse('You have acquired 236 XP and 9 SP.'))
        count.assert_any_call('small_xp_exact_padded')
