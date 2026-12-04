"""Targeted OCR gap observations and conservative green quantity replay."""
import unittest
from unittest.mock import patch
import numpy as np
from targeted_glyph_data import OBSERVATIONS,QUANTITY_VALIDATION
from targeted_glyph_replay import quantity_details,run_targeted_replay
from historical_glyph_batch2 import unpack,reward_cases,word_cases
from historical_glyph_replay import validation_rows
from paired_glyphs import _paired_packed

class TargetedGlyphTests(unittest.TestCase):
    def test_exact_training_masks_and_separate_sources(self):
        self.assertEqual(len(OBSERVATIONS),6)
        sources={x[0] for x in OBSERVATIONS}
        self.assertEqual(len(sources),6)
        self.assertFalse(sources & {x[0] for x in QUANTITY_VALIDATION})
        self.assertFalse(sources & {x[0] for x in list(reward_cases())+list(word_cases())+list(validation_rows())})
        for _,p,label,h,w,lo,hi in OBSERVATIONS:
            a,b=unpack(h,w,lo),unpack(h,w,hi)
            self.assertFalse(np.any(b & ~a))
            self.assertTrue(a[:,0].any() and a[:,-1].any() and b[:,0].any() and b[:,-1].any())

    def test_quantity_requires_positive_exact_numeric_token(self):
        a=np.ones((9,3),bool)
        for value,reason,expected in (
            ('23','verified',(23,'candidate')),
            ('0','verified',(None,'quantity_grammar')),
            ('02','verified',(None,'quantity_grammar')),
            ('1234567890','verified',(None,'quantity_grammar')),
            ('2O','verified',(None,'quantity_grammar')),
            (None,'ambiguous_segmentation',(None,'ambiguous_segmentation'))):
            with patch('paired_glyphs.paired_word_details',return_value=(value,reason)) as read:
                self.assertEqual(quantity_details(a,a),expected)
                read.assert_called_once_with(a,a,'item')

    def test_targeted_replay_reports_denominators_and_rejects_controls(self):
        report=run_targeted_replay()
        self.assertEqual(report['observations'],6)
        self.assertEqual(report['quantity_source_rows'],7)
        self.assertEqual(report['distinct_quantity_pairs'],6)
        for mode in ('previous','expanded'):
            for group,count in (('rewards',12),('words',26),('quantities',7),('synthetic_negatives',60)):
                self.assertEqual(report[mode][group]['cases'],count)
                self.assertEqual(sum(report[mode][group]['outcomes'].values()),count)
            self.assertEqual(report[mode]['synthetic_negatives']['outcomes'],{'correct_reject':60})
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_targeted_replay(),report)
