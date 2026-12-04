"""Full report reuse must preserve independent, coherent counter snapshots."""
import unittest
from unittest.mock import patch
from performance_stats import PerformanceStats,NAMES

class PerformanceReportCacheTests(unittest.TestCase):
    def test_full_report_sorts_only_changed_operations(self):
        stats=PerformanceStats()
        stats.record('hud_update',.002,cpu=.001)
        stats.record('vital_ocr',.2,cpu=.004)
        with patch.object(stats,'_summary',wraps=stats._summary) as summarize:
            first=stats.report()
            self.assertEqual(summarize.call_count,len(NAMES))
            summarize.reset_mock()
            self.assertEqual(stats.report(),first)
            summarize.assert_not_called()
            stats.record('hud_update',.004,failed=True,cpu=.002)
            second=stats.report()
            summarize.assert_called_once()
            self.assertEqual(second['operations']['hud_update']['calls'],2)
            self.assertEqual(second['operations']['hud_update']['errors'],1)
            self.assertEqual(second['operations']['hud_update']['total_thread_cpu_ms'],3)
            self.assertEqual(second['operations']['vital_ocr'],first['operations']['vital_ocr'])
            self.assertEqual(tuple(second['operations']),NAMES)

    def test_full_report_and_targeted_summary_share_cache_without_aliasing(self):
        stats=PerformanceStats()
        stats.record('hud_update',.005)
        target=stats.operation('hud_update')
        target['calls']=999
        first=stats.report()
        self.assertEqual(first['operations']['hud_update']['calls'],1)
        first['operations']['hud_update']['calls']=999
        first['recognition']['outcomes']['native']=999
        with patch.object(stats,'_summary',wraps=stats._summary) as summarize:
            self.assertEqual(stats.operation('hud_update')['calls'],1)
            second=stats.report()
            summarize.assert_not_called()
        self.assertEqual(second['operations']['hud_update']['calls'],1)
        self.assertEqual(second['recognition']['outcomes']['native'],0)
        stats.record_recognition('native')
        stats.record_ocr_fallback()
        stats.observe_queue(4)
        third=stats.report()
        self.assertEqual(third['recognition']['outcomes']['native'],1)
        self.assertEqual(third['recognition']['ocr_fallback_rows'],1)
        self.assertEqual(third['chat_queue_peak_batches'],4)

    def test_concurrent_measurement_does_not_poison_cache_or_mix_snapshot(self):
        stats=PerformanceStats()
        stats.record('hud_update',.001)
        stats.report()
        stats.record('hud_update',.002)
        original=stats._summary
        def concurrent(*args):
            stats.record('hud_update',.003)
            stats.record('vital_ocr',.1)
            stats.record_recognition('native')
            return original(*args)
        with patch.object(stats,'_summary',side_effect=concurrent) as summarize:
            captured=stats.report()
            summarize.assert_called_once()
        self.assertEqual(captured['operations']['hud_update']['calls'],2)
        self.assertEqual(captured['operations']['vital_ocr']['calls'],0)
        self.assertEqual(captured['recognition']['outcomes']['native'],0)
        self.assertEqual(stats.operation('hud_update')['calls'],3)
        refreshed=stats.report()
        self.assertEqual(refreshed['operations']['hud_update']['calls'],3)
        self.assertEqual(refreshed['operations']['vital_ocr']['calls'],1)
        self.assertEqual(refreshed['recognition']['outcomes']['native'],1)
