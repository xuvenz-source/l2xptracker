"""Engine outcomes and latency accounting must not affect reward semantics."""
import unittest
from unittest.mock import patch
from performance_stats import PerformanceStats
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS
from test_small_xp_spacing import rows

class RecognitionMetricsTests(unittest.TestCase):
    def test_native_outcome_counted_once(self):
        _,row=next(rows());stats=PerformanceStats()
        with patch('tracker.performance',stats),patch('tracker.single_ocr',side_effect=AssertionError('native')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 292 XP and 11 SP.')])
        report=stats.report();r=report['recognition']
        self.assertEqual(r['outcomes']['small'],1)
        self.assertEqual(sum(r['outcomes'].values()),1)
        self.assertEqual(r['ocr_fallback_rows'],0)
        self.assertEqual(report['operations']['recognition_small']['calls'],1)
    def test_fallback_counts_rows_not_passes(self):
        _,row=next(rows());stats=PerformanceStats()
        with patch('tracker.performance',stats),patch('tracker.single_ocr',return_value='You have acquired 292 XP and 11 SP.') as ocr:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False)),[('line','You have acquired 292 XP and 11 SP.')])
        self.assertGreaterEqual(ocr.call_count,2)
        r=stats.report()['recognition']
        self.assertEqual(r['ocr_fallback_rows'],1)
        self.assertEqual(r['outcomes']['ocr'],1)
        self.assertEqual(sum(r['outcomes'].values()),1)
    def test_counters_have_fixed_keys_and_bounded_timings(self):
        stats=PerformanceStats()
        stats.record_recognition('arbitrary OCR text')
        for _ in range(300):stats.record('recognition_native',.001)
        report=stats.report()
        self.assertEqual(report['operations']['recognition_native']['recent_samples'],256)
        self.assertEqual(report['operations']['recognition_native']['calls'],300)
        self.assertNotIn('arbitrary OCR text',report['recognition']['outcomes'])

    def test_shared_recognition_timings_are_separate_and_bounded(self):
        stats=PerformanceStats()
        for name in ('recognition_shared_item','recognition_shared_shadow'):
            for _ in range(300):
                stats.record(name,.002)
        report=stats.report()['operations']
        for name in ('recognition_shared_item','recognition_shared_shadow'):
            self.assertEqual(report[name]['calls'],300)
            self.assertEqual(report[name]['recent_samples'],256)
            self.assertEqual(report[name]['p95_ms'],2.0)
        self.assertEqual(report['recognition_fallback']['calls'],0)
