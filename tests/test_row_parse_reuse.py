"""A per-row parse memo cannot collapse votes or survive capture boundaries."""
import unittest
from unittest.mock import patch
import tracker
from chat_style import CUSTOM_COLOURS
from bundle_06348_1538_data import cases


class RowParseReuseTests(unittest.TestCase):
    def test_identical_ocr_votes_parse_once_per_physical_row(self):
        row=next(cases())[3];line='Use Spiritshot: No-Grade.'
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',return_value=line) as ocr,patch('tracker.parse',wraps=tracker.parse) as parse:
            results=list(tracker.configured_ocr_rows([row,row],CUSTOM_COLOURS,use_templates=False))
            self.assertEqual(results,[('line',line),('line',line)])
            self.assertEqual(ocr.call_count,4)
            self.assertEqual(parse.call_count,2)
            print('ROW CONSENSUS PARSES:',2,'for',ocr.call_count,'independent votes')

    def test_conflicting_grades_still_review_and_next_row_is_independent(self):
        row=next(cases())[3]
        no='Use Spiritshot: No-Grade.';other='Use Spiritshot: D Grade.'
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',side_effect=(other,no,no,no,no)) as ocr:
            results=list(tracker.configured_ocr_rows([row,row],CUSTOM_COLOURS,use_templates=False))
            self.assertEqual(results[0][0],'uncertain:consumable')
            self.assertIn(other,results[0][1])
            self.assertEqual(results[1],('line',no))
            self.assertEqual(ocr.call_count,5)
