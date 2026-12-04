"""Avoid loading full original payloads for targeted history and metadata operations."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from history import Archive

class HistoryQueryEfficiencyTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.archive=Archive(Path(temp.name)/'sessions.sqlite3')
        self.data={}
        for i in range(5):
            key=f'session-{i}'
            payload=dict(start=f'2026-12-04T00:0{i}:00',end=f'2026-12-04T00:0{i}:30',seconds=30,events=[['2026-12-04T00:00:01','xp','You','XP / SP',100+i,5,'fixture']]*100,raw=[],gaps=0,reviews=[],next_review=1,complete=True,marker=key)
            self.archive.save(key,key,payload)
            self.data[key]=payload

    def test_targeted_record_matches_existing_full_api_without_decoding_unrelated_rows(self):
        expected=self.archive.records()['session-2']
        with patch('history.json.loads',wraps=json.loads) as loads:
            self.assertEqual(self.archive.record('session-2'),expected)
            loads.assert_called_once()
            self.assertIn('session-2',loads.call_args.args[0])
            with self.assertRaises(KeyError):self.archive.record('missing')
            loads.assert_called_once()
        self.archive.rename('session-2','Renamed session')
        self.assertEqual(self.archive.record('session-2')['name'],'Renamed session')

    def test_structure_only_reads_skip_original_payloads_and_keep_group_links(self):
        archive=self.archive
        group=archive.merge(['session-0','session-1'],'Group')
        folder=archive.create_folder('Farm')
        archive.move_entries([group,'session-2'],folder)
        with archive.db() as db:
            structure=archive._organised(db,structure_only=True)
        full=archive.organised_records()
        self.assertEqual(set(structure),set(full))
        for key,record in full.items():
            self.assertEqual(structure[key],dict(record,data={} if record['kind']=='original' else record['data']))
        self.assertEqual(structure[group]['data']['sources'],['session-0','session-1'])
        self.assertEqual(structure[group]['folder'],folder)

    def test_move_merge_group_drop_and_delete_never_decode_original_payloads(self):
        archive=self.archive
        folder=archive.create_folder('Farm')
        with patch('history.json.loads',wraps=json.loads) as loads:
            archive.move_entries(['session-0','session-1'],folder)
            group=archive.merge(['session-0','session-1'],'Group')
            parent=archive.merge([group,'session-2'],'Parent')
            self.assertTrue(archive.add_to_group(group,['session-3']))
            self.assertEqual(archive.delete_entries(['session-1']),{'session-1'})
            for call in loads.call_args_list:
                self.assertNotIn('"marker"',call.args[0])
                self.assertNotIn('"events"',call.args[0])
        records=archive.organised_records()
        self.assertEqual(records[group]['folder'],folder)
        self.assertEqual(records[group]['data']['sources'],['session-0','session-3'])
        self.assertEqual(records[parent]['data']['sources'],['session-0','session-2','session-3'])
        for key,payload in self.data.items():
            if key!='session-1':self.assertEqual(records[key]['data'],payload)
        self.assertEqual(archive.summary(parent)['kills'],300)

    def test_structural_operations_do_not_rewrite_unselected_original_data(self):
        archive=self.archive
        with archive.db() as db:
            before=db.execute("SELECT id,data FROM sessions WHERE kind='original' ORDER BY id").fetchall()
        folder=archive.create_folder('Farm')
        archive.set_default_folder(folder)
        group=archive.merge(['session-0','session-1'],'Group')
        archive.move_entries(['session-0',group],folder)
        archive.delete_entries([folder])
        with archive.db() as db:
            after=db.execute("SELECT id,data FROM sessions WHERE kind='original' ORDER BY id").fetchall()
        self.assertEqual(before,after)
        self.assertEqual(archive.default_folder(),'')


    def test_targeted_summary_decodes_only_selected_unique_originals(self):
        archive=self.archive
        group=archive.merge(['session-0','session-1'],'Group')
        parent=archive.merge([group,'session-1','session-2'],'Parent')
        full=archive.records()
        expected=archive.summary(parent,full)
        with patch('history.json.loads',wraps=json.loads) as loads:
            actual=archive.summary(parent)
            self.assertEqual(actual,expected)
            self.assertEqual(loads.call_count,4)
            self.assertNotIn('session-3',' '.join(c.args[0] for c in loads.call_args_list))
            self.assertNotIn('session-4',' '.join(c.args[0] for c in loads.call_args_list))
        with patch('history.json.loads',wraps=json.loads) as loads:
            self.assertEqual(archive.summary('session-0'),archive.summary('session-0',full))
            loads.assert_called_once()

    def test_targeted_report_reads_share_transaction_and_missing_sources_fail(self):
        archive=self.archive
        group=archive.merge(['session-0','session-1'],'Group')
        original=archive._record
        connections=[]
        def checked(db,key):
            self.assertTrue(db.in_transaction)
            connections.append(db)
            return original(db,key)
        with patch.object(archive,'_record',side_effect=checked):
            self.assertEqual(archive.summary(group)['kills'],200)
        self.assertEqual(len(connections),3)
        self.assertTrue(all(db is connections[0] for db in connections))
        with archive.db() as db:
            db.execute("DELETE FROM sessions WHERE id='session-1'")
        with self.assertRaisesRegex(ValueError,'missing or invalid'):
            archive.summary(group)

    def test_unrelated_invalid_json_does_not_prevent_targeted_report(self):
        archive=self.archive
        expected=archive.summary('session-0')
        with archive.db() as db:
            db.execute("UPDATE sessions SET data='not json' WHERE id='session-4'")
        self.assertEqual(archive.summary('session-0'),expected)
        self.assertFalse(archive.inspect()['ok'])
        with self.assertRaises(ValueError):archive.records()
        with self.assertRaises(ValueError):archive.summary('session-4')

    def test_streamed_overview_matches_full_structure_and_summaries(self):
        archive=self.archive
        group=archive.merge(['session-0','session-1'],'Group')
        parent=archive.merge([group,'session-1','session-2'],'Parent')
        folder=archive.create_folder('Farm')
        archive.move_entries([parent,'session-4'],folder)
        full=archive.organised_records()
        expected=archive.table_summaries(full)
        with patch.object(archive,'records',side_effect=AssertionError('all payloads')),patch.object(archive,'organised_records',side_effect=AssertionError('all organised payloads')),patch('history.cost_report',side_effect=AssertionError('eager details')):
            records,summaries=archive.overview()
            self.assertEqual(summaries,expected)
            self.assertEqual(archive.table_summaries(),expected)
        for key,record in full.items():
            self.assertEqual(records[key],dict(record,data={} if record['kind']=='original' else record['data']))
        self.assertEqual(summaries[parent]['kills'],300)
        self.assertEqual(records[parent]['folder'],folder)

    def test_overview_structure_and_original_reads_share_one_transaction(self):
        archive=self.archive
        original=archive._organised
        seen=[]
        def checked(db,*,structure_only=False):
            self.assertTrue(db.in_transaction)
            self.assertTrue(structure_only)
            db.set_trace_callback(seen.append)
            return original(db,structure_only=structure_only)
        with patch.object(archive,'_organised',side_effect=checked):
            records,summaries=archive.overview()
        self.assertTrue(any("SELECT id,data FROM sessions WHERE kind='original'" in sql for sql in seen))
        self.assertEqual(set(records),set(summaries))
        self.assertTrue(all(r['data']=={} for r in records.values()))

    def test_payload_free_details_match_full_original_and_merged_reports(self):
        archive=self.archive
        group=archive.merge(['session-0','session-1'],'Group')
        parent=archive.merge([group,'session-1','session-2'],'Parent')
        for key in ('session-0',group,parent):
            full=archive.summary(key)
            compact=archive.summary(key,include_payload=False)
            self.assertEqual(compact,{k:v for k,v in full.items() if k not in ('data','raw','events')})
            self.assertIn('events',full)
            self.assertIn('raw',full)
            self.assertIn('data',full)
