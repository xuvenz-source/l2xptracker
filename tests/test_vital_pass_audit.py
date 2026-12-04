"""Fixed-size per-pass OCR outcome diagnostics, no recognition policy changes."""
import unittest
from unittest.mock import patch
from performance_stats import PerformanceStats,VITAL_PASSES,VITAL_PASS_OUTCOMES
from vitals import read_vital_pair
from test_vital_responsiveness import digits

class VitalPassAuditTests(unittest.TestCase):
    def test_five_pass_outcomes_and_early_stop(self):
        stats=PerformanceStats()
        cases=(
            (['58/187','58/187','58/187'],(58,187)),
            (['58/187','100/187','bad',RuntimeError('timeout'),'58/187'],(58,187)),
            (['58/187','59/187','bad'],None),
        )
        for votes,expected in cases:
            with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=votes) as read:
                self.assertEqual(read_vital_pair(digits(),.31),expected)
                self.assertEqual(read.call_count,len(votes))
        report=stats.report()['vital_fallback']
        passes=report['pass_audit']['passes']
        self.assertEqual(tuple(passes),VITAL_PASSES)
        self.assertEqual([sum(row.values()) for row in passes.values()],[3]*5)
        self.assertEqual(passes['neutral_min_115']['compatible'],3)
        self.assertEqual(passes['neutral_min_140']['fill_mismatch'],1)
        self.assertEqual(passes['neutral_min_100']['unparseable'],2)
        self.assertEqual(passes['luminance_140']['runtime_error'],1)
        self.assertEqual(passes['luminance_175']['compatible'],1)
        self.assertEqual(passes['luminance_175']['not_run'],2)
        self.assertEqual(sum(sum(v for k,v in row.items() if k!='not_run') for row in passes.values()),11)
        self.assertEqual(report['input_audit']['ocr_calls'],11)

    def test_detached_fixed_labels_and_missing_fill(self):
        stats=PerformanceStats()
        before=stats.report()['vital_fallback']['pass_audit']
        for invalid in (None,('compatible',),('compatible','compatible','unknown'),('not_run',)*3,([],)*3):
            stats.record_vital_pass_audit(invalid)
        with patch('vitals.performance',stats):
            self.assertIsNone(read_vital_pair(digits(),None))
        self.assertEqual(stats.report()['vital_fallback']['pass_audit'],before)
        stats.record_vital_pass_audit(('compatible',)*3)
        report=stats.report()['vital_fallback']['pass_audit']
        report['passes'][VITAL_PASSES[0]]['compatible']=999
        self.assertEqual(stats.report()['vital_fallback']['pass_audit']['passes'][VITAL_PASSES[0]]['compatible'],1)
        self.assertEqual(set(report['passes'][VITAL_PASSES[0]]),set(VITAL_PASS_OUTCOMES))
