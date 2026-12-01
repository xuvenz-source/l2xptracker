"""Comparison-only, bounded strict abstention diagnostics."""
import unittest
from unittest.mock import patch
import numpy as np
from paired_glyphs import paired_word,paired_word_details,_paired_packed
from shared_item import item_candidate,strict_failure_reason
from test_yellow_loot_06321 import rows
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS


class StrictReasonTests(unittest.TestCase):
    def setUp(self):
        _paired_packed.cache_clear()
        self.addCleanup(_paired_packed.cache_clear)

    def test_fixed_reasons_and_cache(self):
        low=np.ones((9,1),bool)
        bits=np.packbits(low).tobytes()
        self.assertEqual(paired_word_details(low,low,'invalid'),(None,'unsupported_profile'))
        self.assertEqual(paired_word_details(low,low[:8],'item'),(None,'geometry'))
        self.assertEqual(paired_word_details(~low,low,'item'),(None,'non_nested'))
        self.assertEqual(paired_word_details(~low,~low,'item'),(None,'boundary'))
        with patch('paired_glyphs.profile_index',return_value={1:{bits:{'l'}}}):
            self.assertEqual(paired_word_details(low,low,'item'),('l','verified'))
            first=_paired_packed.cache_info()
            self.assertEqual(paired_word(low,low,'item'),'l')
            self.assertEqual(_paired_packed.cache_info().hits,first.hits+1)
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',return_value={}):
            self.assertEqual(paired_word_details(low,low,'item'),(None,'no_common_segmentation'))
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',return_value={1:{bits:{'l','I'}}}):
            self.assertEqual(paired_word_details(low,low,'item'),(None,'ambiguous_segmentation'))

    def test_role_and_layout_reasons(self):
        name,row=list(rows())[1]
        candidate=item_candidate(row,'adena')
        self.assertIsNotNone(candidate)
        self.assertEqual(strict_failure_reason(row[:,30:],'adena',candidate),'layout')
        self.assertEqual(strict_failure_reason(row,'adena',('Other has earned Wolf Pelt.',('implicit',('Other','Wolf Pelt',1)))),'grammar')
        with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')):
            self.assertEqual(strict_failure_reason(row,'adena',candidate),'prefix_no_common_segmentation')
        with patch('paired_glyphs.paired_word_details',side_effect=[('You','verified'),('have','verified'),('earned','verified'),(None,'ambiguous_segmentation')]):
            self.assertEqual(strict_failure_reason(row,'adena',candidate),'name_ambiguous_segmentation')

    def test_abstention_diagnosis_never_changes_emitted_reward(self):
        name,row=list(rows())[1]
        line='You have earned '+name+'.'
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line),patch('shared_item.strict_item_candidate',return_value=None),patch('shared_item.strict_failure_reason',return_value='name_no_common_segmentation'),patch('experimental_tahoma.count') as count:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
        count.assert_any_call('shared_item_strict_reason_name_no_common_segmentation')
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line),patch('shared_item.strict_item_candidate',return_value=None),patch('shared_item.strict_failure_reason',side_effect=RuntimeError('diagnostic failure')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
