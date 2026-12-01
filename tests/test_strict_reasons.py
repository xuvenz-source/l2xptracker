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
        damaged=row.copy();damaged[0,100]=(255,255,0)
        self.assertEqual(strict_failure_reason(damaged,'adena',candidate),'layout')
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


    def test_pooled_abstention_reasons_and_original_candidate(self):
        from shared_item import item_candidate_details
        name,row=list(rows())[1]
        candidate=item_candidate(row,'adena')
        self.assertEqual(item_candidate_details(row,'adena'),(candidate,'candidate'))
        self.assertEqual(item_candidate_details(row[:2],'adena'),(None,'geometry'))
        self.assertEqual(item_candidate_details(np.zeros_like(row),'adena'),(None,'glyph_height'))
        damaged=row.copy();damaged[0,100]=(255,255,0)
        self.assertEqual(item_candidate_details(damaged,'adena'),(None,'edge_pixels'))
        with patch('shared_item.decode_word',return_value=None) as decode:
            self.assertEqual(item_candidate_details(row,'adena'),(None,'unknown_word'))
            decode.assert_called_once()
        line='You have earned '+name+'.'
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line),patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')),patch('experimental_tahoma.count') as count:
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(out,[('line',line)])
        count.assert_any_call('shared_item_adena_reason_unknown_word')


    def test_shared_colour_masks_match_legacy_rules(self):
        from shared_item import _item_masks
        from chat_native import colour_mask
        rng=np.random.default_rng(6324)
        # Exact boundary values, saturated pixels, and random backgrounds.
        levels=np.array([0,89,90,99,100,119,120,179,180,194,195,229,230,249,250,255],dtype=np.uint8)
        boundary=np.stack(np.meshgrid(levels,levels,levels,indexing='ij'),axis=-1).reshape(16,256,3)
        for row in (boundary,rng.integers(0,256,size=(19,345,3),dtype=np.uint8),list(rows())[1][1]):
            r,g,b=row.astype(np.int16).transpose(2,0,1)
            for mask,t in zip(_item_masks(row,'item'),(230,250)):
                old=(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120)
                np.testing.assert_array_equal(mask,old)
            for mask,t in zip(_item_masks(row,'adena'),(180,195)):
                np.testing.assert_array_equal(mask,colour_mask(row,'adena',t))
