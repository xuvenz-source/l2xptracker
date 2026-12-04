import unittest,tkinter as tk
from unittest.mock import patch
from status_telemetry import ProcessSampler,telemetry_values,working_set
from prestige_art import CardTrim
from appearance import theme_palette

class TelemetryTests(unittest.TestCase):
    def test_cpu_baseline_and_multicore(self):
        s=ProcessSampler()
        self.assertIsNone(s.sample(10,1))
        self.assertAlmostEqual(s.sample(12,4),150)
        self.assertIsNone(s.sample(12,4))
        self.assertAlmostEqual(s.sample(14,5),50)
    def test_unknown_values_never_invented(self):
        self.assertEqual(telemetry_values(None,None,None,None),('CPU —','RAM —','Queue —','OCR —'))
        self.assertEqual(telemetry_values(25,10485760,3,51.5),('CPU 25.0%','RAM 10 MiB','Queue 3','OCR 52 ms'))
        with patch('status_telemetry.os.name','posix'):self.assertIsNone(working_set())
    def test_trim_switching(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display')
        try:
            root.geometry('320x100')
            trim=CardTrim(root);trim.configure(width=320);trim.pack(fill='x');root.update()
            self.assertGreaterEqual(trim.winfo_width(),8,'Canvas must be laid out before checking decoration')
            trim.draw(theme_palette('prestige','dark'),'prestige');root.update_idletasks()
            self.assertEqual(int(trim.cget('height')),8)
            self.assertGreater(len(trim.find_all()),1)
            trim.draw(theme_palette('classic','light'),'classic');root.update_idletasks()
            self.assertEqual(int(trim.cget('height')),1)
            self.assertEqual(len(trim.find_all()),1)
        finally:root.destroy()

    def test_targeted_operation_summary_matches_full_report(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        self.assertEqual(stats.operation('chat_ocr_call'),stats.report()['operations']['chat_ocr_call'])
        for i in range(300):
            stats.record('chat_ocr_call',i/1000,i%3==0)
        stats.record('recognition_shared_stack_partial',.001)
        stats.record('hud_update',.002)
        stats.record('dashboard_refresh',.003)
        stats.record('startup_ui',.004)
        stats.record('startup_update_check',.005)
        summary=stats.operation('chat_ocr_call')
        self.assertEqual(summary,stats.report()['operations']['chat_ocr_call'])
        self.assertEqual(summary['recent_samples'],256)
        self.assertEqual(summary['calls'],300)
        self.assertEqual(summary['errors'],100)
        self.assertEqual(stats.operation('recognition_shared_stack_partial')['calls'],1)
        self.assertEqual(stats.operation('hud_update')['p50_ms'],2)
        self.assertEqual(stats.operation('dashboard_refresh')['p50_ms'],3)
        self.assertEqual(stats.operation('startup_ui')['p50_ms'],4)
        self.assertEqual(stats.operation('startup_update_check')['p50_ms'],5)

    def test_status_strip_queries_only_ocr_operation(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from status_strip import StatusStrip
        strip=SimpleNamespace(next_sample=0,app=SimpleNamespace(jobs=None,running=False,pending=0),
                              sampler=Mock(),labels=[Mock() for _ in range(4)])
        strip.sampler.sample.return_value=10
        with patch('status_strip.performance') as stats,patch('status_strip.working_set',return_value=10485760):
            stats.operation.return_value={'p50_ms':42}
            StatusStrip.refresh(strip,now=10)
            StatusStrip.refresh(strip,now=11)
            stats.operation.assert_called_once_with('chat_ocr_call')
            stats.report.assert_not_called()
            strip.labels[-1].configure.assert_called_once_with(text='OCR 42 ms')

    def test_cumulative_cpu_timings_distinguish_waiting_and_unmeasured_samples(self):
        from performance_stats import PerformanceStats,LIMIT
        stats=PerformanceStats()
        for _ in range(LIMIT+5):
            stats.record('chat_overlap',.003,cpu=.001)
        stats.record('chat_overlap',.002)
        result=stats.operation('chat_overlap')
        self.assertEqual(result['recent_samples'],LIMIT)
        self.assertEqual(result['calls'],LIMIT+6)
        self.assertEqual(result['thread_cpu_samples'],LIMIT+5)
        self.assertAlmostEqual(result['total_thread_cpu_ms'],LIMIT+5)
        self.assertAlmostEqual(result['total_wall_ms'],3*(LIMIT+5)+2)
        self.assertIsNone(stats.operation('vital_ocr')['total_thread_cpu_ms'])
        with patch('performance_stats.time.perf_counter',side_effect=[10,10.125]),patch('performance_stats.time.thread_time',side_effect=[2,2.015]):
            with stats.timed('vital_decode'):pass
        result=stats.operation('vital_decode')
        self.assertEqual(result['total_thread_cpu_ms'],15)
        self.assertEqual(result['total_wall_ms'],125)
        self.assertEqual(result,stats.report()['operations']['vital_decode'])

    def test_operation_summary_cache_reuses_only_unchanged_measurements(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        stats.record('chat_ocr_call',.05,cpu=.002)
        with patch.object(stats,'_summary',wraps=stats._summary) as summarize:
            first=stats.operation('chat_ocr_call')
            for _ in range(100):self.assertEqual(stats.operation('chat_ocr_call'),first)
            summarize.assert_called_once()
            first['p50_ms']=-1
            self.assertEqual(stats.operation('chat_ocr_call')['p50_ms'],50)
            stats.record('hud_update',.1)
            self.assertEqual(stats.operation('chat_ocr_call')['calls'],1)
            summarize.assert_called_once()
            stats.record('chat_ocr_call',.15,failed=True,cpu=.004)
            latest=stats.operation('chat_ocr_call')
            self.assertEqual(latest['calls'],2)
            self.assertEqual(latest['errors'],1)
            self.assertEqual(latest['p95_ms'],150)
            self.assertEqual(summarize.call_count,2)
            self.assertEqual(latest,stats.report()['operations']['chat_ocr_call'])

    def test_concurrent_record_during_summary_does_not_cache_stale_result(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats();stats.record('chat_ocr_call',.05)
        original=stats._summary
        def calculate(*args):
            stats.record('chat_ocr_call',.15)
            return original(*args)
        with patch.object(stats,'_summary',side_effect=calculate):
            self.assertEqual(stats.operation('chat_ocr_call')['calls'],1)
        self.assertEqual(stats.operation('chat_ocr_call')['calls'],2)
        self.assertEqual(stats.operation('chat_ocr_call')['p95_ms'],150)

    def test_cpu_sampler_does_not_bridge_invalid_clock_endpoints(self):
        s=ProcessSampler()
        self.assertIsNone(s.sample(0,0))
        self.assertAlmostEqual(s.sample(1,.1),10)
        for i,bad in enumerate((float('nan'),float('inf'),float('-inf'),-1)):
            wall=3+i*3
            self.assertIsNone(s.sample(wall,bad))
            self.assertIsNone(s.previous)
            self.assertIsNone(s.sample(wall+1,i+1))
            self.assertAlmostEqual(s.sample(wall+2,i+1.1),10)
        self.assertIsNone(s.sample(float('nan'),10))
        self.assertIsNone(s.sample(20,10))
        self.assertAlmostEqual(s.sample(21,10.1),10)
