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
    def test_partial_rewards_overlap_folders_and_checkpoints(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(Path(d)/'archive.sqlite3')
            first=data(0.1,20,30,'2026-01-01T00:00:01')
            first['events']=[('t','xp','You','XP / SP',None,9,'partial'),
                             ('t','xp','You','XP / SP',20,None,'partial'),
                             ('t','consumable','You','Shot',5,0,'used'),
                             ('t','adena','You','Adena',30,0,'reward'),
                             ('t','adena','Other','Adena',999,0,'party')]
            first['reviews']=[dict(id=1,timestamp='t',text='partial',event_index=0,sp_counted=9)]
            first['next_review']=2
            first['complete']=False
            a.save('a','A',first)
            a.save('b','B',data(0.2,40,50,'2026-01-01T00:00:02'))
            empty=data(0.3,0,0,'2026-01-01T00:00:03')
            empty['events']=[]
            a.save('c','C',empty)
            group=a.merge(['c','a'],'Group')
            parent=a.merge([group,'a','b'],'Parent')
            folder=a.create_folder('Farm')
            a.move_entries([parent],folder)
            records=a.organised_records()
            fast=a.table_summaries(records)
            self.assertNotIn(folder,fast)
            for key,row in fast.items():
                full=a.summary(key,records)
                for field in ('seconds','start','kills','pending','complete','sources'):
                    self.assertEqual(row[field],full[field],(key,field))
                for field in (('You','XP / SP'),('You','Adena')):
                    self.assertEqual(row['totals'][field],full['totals'][field])
            self.assertEqual(fast[parent]['totals']['You','XP / SP'],60)
            self.assertEqual(fast[parent]['totals']['You','Adena'],80)
            self.assertEqual(fast[parent]['kills'],3)
            self.assertEqual(fast[parent]['pending'],1)
            self.assertFalse(fast[parent]['complete'])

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

    def test_history_filters_keep_ancestors_and_do_not_modify_archive(self):
        from history_ui import filtered_history_paths
        from history import history_forest
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            arc.save('a','Pincher morning',data(100,20,30))
            row=data(200,40,60);row['complete']=False
            row['reviews']=[dict(id=1,timestamp='t',text='review')]
            row['next_review']=2
            arc.save('b','Wolf evening',row)
            group=arc.merge(['a','b'],'Daily farm')
            folder=arc.create_folder('Character')
            arc.move_entries([group],folder)
            records=arc.organised_records();summaries=arc.table_summaries(records)
            paths=list(history_forest(records,summaries))
            before=arc.path.read_bytes()
            self.assertEqual(filtered_history_paths(paths,records,summaries,'','All entries'),paths)
            result=filtered_history_paths(paths,records,summaries,'morning pincher','Original sessions')
            self.assertIn('a',[p[-1] for p in result])
            self.assertNotIn('b',[p[-1] for p in result])
            self.assertIn(group,[p[-1] for p in result])
            self.assertIn(folder,[p[-1] for p in result])
            for kind in ('Needs review','Checkpoints'):
                result=filtered_history_paths(paths,records,summaries,'',kind)
                self.assertIn('b',[p[-1] for p in result])
                self.assertNotIn('a',[p[-1] for p in result])
            self.assertEqual(filtered_history_paths(paths,records,summaries,'no match'),[])
            self.assertEqual(arc.path.read_bytes(),before)

    def test_history_detail_summary_is_written_once_and_repeated_selection_is_noop(self):
        from history_ui import HistoryWindow
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            arc.save('a','Morning',data(100,20,30))
            window=HistoryWindow.__new__(HistoryWindow)
            window.archive=arc;window.records,window.summaries=arc.overview()
            window.selected_records=Mock(return_value=['a'])
            window.loot=Mock();window.details=Mock()
            window.loot.get_children.return_value=()
            window.row_records={'row':'a'}
            window.detail()
            window.details.set.assert_called_once()
            summary=window.details.set.call_args.args[0]
            self.assertIn('Morning',summary)
            self.assertIn('Kills:',summary)
            window.detail()
            window.details.set.assert_called_once()
            window.loot.delete.assert_called_once()
            # Refresh must invalidate the display, even for the same selection.
            window._detail_view=None;window.detail_cache=None
            window.detail()
            self.assertEqual(window.details.set.call_count,2)

    def test_history_window_refresh_uses_overview_and_targeted_details(self):
        from history_ui import HistoryWindow
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            arc.save('a','Morning',data(100,20,30))
            arc.save('b','Evening',data(200,40,60))
            window=HistoryWindow.__new__(HistoryWindow)
            window.archive=arc;window.cancel_drag=Mock();window.archive_count=Mock()
            window.destination=Mock();window.render_tree=Mock()
            with patch.object(arc,'organised_records',side_effect=AssertionError('full history load')):
                window.refresh(['a'])
                window.render_tree.assert_called_once_with(['a'])
                self.assertEqual(window.records['a']['data'],{})
                self.assertEqual(window.records['b']['data'],{})
                window.selected_records=Mock(return_value=['a'])
                window.loot=Mock();window.details=Mock()
                window.loot.get_children.return_value=()
                window.row_records={'row':'a'}
                with patch.object(arc,'summary',wraps=arc.summary) as detail:
                    window.detail();window.detail()
                    detail.assert_called_once_with('a',include_payload=False)
                self.assertIn('Morning',window.details.set.call_args.args[0])

    def test_detail_cache_drops_payloads_and_releases_on_deselection(self):
        from history_ui import HistoryWindow
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            arc.save('a','Morning',data(100,20,30))
            window=HistoryWindow.__new__(HistoryWindow)
            window.archive=arc;window.records,window.summaries=arc.overview()
            window.selected_records=Mock(return_value=['a'])
            window.loot=Mock();window.details=Mock()
            window.loot.get_children.return_value=()
            window.row_records={'row':'a'}
            window.detail()
            for key in ('data','events','raw'):
                self.assertNotIn(key,window.detail_cache[1])
            window.selected_records.return_value=[]
            window.detail()
            self.assertIsNone(window.detail_cache)

    def test_archive_memory_benchmark_reports_parity_and_allocation_metrics(self):
        from benchmark_history import run_archive
        result=run_archive(4,30,2)
        self.assertTrue(result['overview']['equal_table_values'])
        self.assertTrue(result['selected_detail']['equal_report_values'])
        for section,variants in (('overview',('previous_full','streamed')),
                                 ('selected_detail',('full_payload','aggregate_only'))):
            for variant in variants:
                metrics=result[section][variant]
                self.assertGreater(metrics['traced_retained_bytes'],0)
                self.assertGreaterEqual(metrics['traced_peak_bytes'],metrics['traced_retained_bytes'])
                self.assertGreaterEqual(metrics['elapsed_with_tracing_ms'],0)
        self.assertIn('not process working set',result['scope'])

    def test_history_paths_cache_only_reuses_current_overview(self):
        from history_ui import HistoryWindow,history_forest
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            arc.save('a','Morning',data(100,20,30))
            arc.save('b','Evening',data(200,40,60))
            group=arc.merge(['a','b'],'Group')
            window=HistoryWindow.__new__(HistoryWindow)
            window.records,window.summaries=arc.overview()
            with patch('history_ui.history_forest',wraps=history_forest) as forest:
                first=window.history_paths()
                for _ in range(50):self.assertIs(window.history_paths(),first)
                forest.assert_called_once()
                arc.save('c','Later',data(100,10,20))
                window.records,window.summaries=arc.overview()
                fresh=window.history_paths()
                self.assertEqual(forest.call_count,2)
                self.assertIn(('c',),fresh)
                self.assertIn((group,'a'),fresh)
                self.assertIsNot(first,fresh)

    def test_filter_shared_original_matches_keep_each_exact_ancestor(self):
        from history_ui import filtered_history_paths
        from history import history_forest
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            for key,name in [('a','Pincher'),('b','Wolf'),('c','Spider')]:
                arc.save(key,name,data(100,20,30))
            one=arc.merge(['a','b'],'First')
            two=arc.merge(['a','c'],'Second')
            records,summaries=arc.overview()
            paths=list(history_forest(records,summaries))
            actual=filtered_history_paths(paths,records,summaries,'pincher','Original sessions')
            self.assertEqual(set(actual),{(one,),(one,'a'),(two,),(two,'a')})
            self.assertEqual(actual,[p for p in paths if p in actual])

    def test_render_tree_reads_filters_once_and_preserves_shared_selection(self):
        import tkinter as tk
        from tkinter import ttk
        from history_ui import HistoryWindow
        from unittest.mock import Mock
        import json
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(root.destroy);root.withdraw()
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'archive.sqlite3')
            for key,name in [('a','Pincher'),('b','Wolf'),('c','Spider')]:
                arc.save(key,name,data(100,20,30))
            one=arc.merge(['a','b'],'First')
            two=arc.merge(['a','c'],'Second')
            w=HistoryWindow.__new__(HistoryWindow)
            w.records,w.summaries=arc.overview()
            w.tree=ttk.Treeview(root,columns=tuple(str(i) for i in range(7)))
            w.row_records={};w.archive_count=tk.StringVar(master=root)
            w.selection_count=tk.StringVar(master=root);w.action_entries={}
            w.search=Mock();w.search.get.return_value=''
            w.kind_filter=Mock();w.kind_filter.get.return_value='All entries'
            w.detail=Mock()
            w.render_tree()
            row=lambda *p:json.dumps(p,separators=(',',':'))
            w.tree.selection_set(row(one,'a'),row(two,'a'))
            w.tree.item(row(one),open=True)
            w.search.get.return_value='pincher'
            w.search.get.reset_mock();w.kind_filter.get.reset_mock()
            w.render_tree()
            w.search.get.assert_called_once();w.kind_filter.get.assert_called_once()
            self.assertEqual(set(w.tree.selection()),{row(one,'a'),row(two,'a')})
            self.assertEqual(w.archive_count.get(),'1 / 3 sessions')
            self.assertEqual(w.selection_count.get(),'1 selected')
            w.search.get.return_value=''
            w.render_tree()
            self.assertTrue(w.tree.item(row(one),'open'))

    def test_group_validation_benchmark_reports_parity_and_memory(self):
        from benchmark_history import run_group_validation
        report=run_group_validation(20,3)
        self.assertTrue(report['equal_issue_counts'])
        self.assertEqual(report['child_links'],83)
        for key in ('previous','eager_source_sets','reused_source_sets'):
            m=report[key]
            self.assertGreaterEqual(m['traced_peak_bytes'],m['traced_retained_bytes'])
            self.assertGreaterEqual(m['elapsed_with_tracing_ms'],0)

    def test_backup_io_benchmark_verifies_data_parity_and_copy_size(self):
        from benchmark_history import run_backup_io
        report=run_backup_io(3,10,1)
        self.assertTrue(report['equal_session_data'])
        self.assertGreater(report['snapshot_bytes'],0)
        self.assertEqual(report['snapshot_bytes'],report['redundant_copy_bytes_avoided'])
        self.assertGreaterEqual(report['copy_based_median_ms'],0)
        self.assertGreaterEqual(report['direct_median_ms'],0)
