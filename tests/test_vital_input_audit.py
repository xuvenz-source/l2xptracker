"""Audit repeated OCR inputs without changing recognition or scheduling."""
import unittest
from unittest.mock import patch
import numpy as np
from performance_stats import PerformanceStats
from vitals import read_vital_pair
from test_vital_responsiveness import digits

class VitalInputAuditTests(unittest.TestCase):
    def test_identical_standard_inputs_are_not_independent_preprocessing(self):
        stats=PerformanceStats()
        with patch('vitals.performance',stats),patch('pytesseract.image_to_string',return_value='58/187') as ocr:
            self.assertEqual(read_vital_pair(digits(),.31),(58,187))
            self.assertEqual(ocr.call_count,3)
        result=stats.report()['vital_fallback']['input_audit']
        self.assertEqual((result['ocr_calls'],result['distinct_inputs'],result['repeated_inputs']),(3,1,2))
        self.assertEqual(result['accepted_repeated_only'],1)
        self.assertEqual(result['accepted_distinct_support'],0)

    def test_different_psm_and_scale_count_as_distinct_inputs(self):
        stats=PerformanceStats()
        with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=['58/187','','','58/187','']):
            self.assertEqual(read_vital_pair(digits(),.31),(58,187))
        result=stats.report()['vital_fallback']['input_audit']
        self.assertEqual((result['ocr_calls'],result['distinct_inputs'],result['repeated_inputs']),(5,2,3))
        self.assertEqual(result['accepted_distinct_support'],1)

    def test_distinct_masks_and_same_input_conflicts(self):
        stats=PerformanceStats()
        a=np.ones((12,100),bool);b=a.copy();b[4,4]=False
        with patch('vitals.performance',stats),patch('vitals._standard_masks',return_value=(a,b,a)),patch('vitals._alternate_masks',return_value=(a,b)),patch('pytesseract.image_to_string',side_effect=['58/187','58/187','59/187']):
            self.assertIsNone(read_vital_pair(digits(),.31))
        result=stats.report()['vital_fallback']['input_audit']
        self.assertEqual(result['same_input_conflicts'],1)
        self.assertEqual(result['abstained'],1)
        self.assertEqual(result['distinct_inputs'],2)

    def test_timeout_counts_as_attempted_input_not_a_vote(self):
        stats=PerformanceStats()
        with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=['58/187',RuntimeError('timeout'),'58/187']):
            self.assertEqual(read_vital_pair(digits(),.31),(58,187))
        result=stats.report()['vital_fallback']['input_audit']
        self.assertEqual(result['ocr_calls'],3)
        self.assertEqual(result['accepted_repeated_only'],1)
        result['ocr_calls']=999
        self.assertEqual(stats.report()['vital_fallback']['input_audit']['ocr_calls'],3)
