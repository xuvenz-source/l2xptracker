import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from history import Archive
from test_v016 import data
from performance_stats import PerformanceStats,LIMIT
from benchmark_history import run

class HistoryPerformanceTests(unittest.TestCase):
    def test_table_matches_detail_without_detail_reports(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(Path(d)/'archive.sqlite3')
            for i in 'abc':a.save(i,i,data(100,20,30))
            g=a.merge(['a','b'],'Group');h=a.merge([g,'a','c'],'Parent')
            records=a.organised_records();full={i:a.summary(i,records) for i in records}
            with patch('history.cost_report',side_effect=AssertionError('eager detail')),patch('history.party_report',side_effect=AssertionError('eager party')):
                fast=a.table_summaries(records)
            for i,s in fast.items():
                for field in ('seconds','start','kills','pending','complete','sources'):
                    self.assertEqual(s[field],full[i][field])
                for k in (('You','XP / SP'),('You','Adena')):self.assertEqual(s['totals'][k],full[i]['totals'][k])
            self.assertEqual(fast[h]['seconds'],300)
            a.save('a','a',data(500,100,300))
            self.assertEqual(a.table_summaries()[h]['seconds'],700)
    def test_benchmark_equivalence(self):
        self.assertTrue(run(12,10,3)['equal_table_values'])
    def test_timing_is_bounded_and_counts_errors(self):
        p=PerformanceStats()
        for _ in range(LIMIT+5):p.record('chat_batch',.01)
        with self.assertRaises(RuntimeError):
            with p.timed('chat_batch'):raise RuntimeError()
        p.observe_queue(7);p.observe_queue(1)
        r=p.report();b=r['operations']['chat_batch']
        self.assertEqual(b['calls'],LIMIT+6);self.assertEqual(b['recent_samples'],LIMIT)
        self.assertEqual(b['errors'],1);self.assertEqual(r['chat_queue_peak_batches'],7)
        self.assertEqual(b['p95_ms'],10.)
