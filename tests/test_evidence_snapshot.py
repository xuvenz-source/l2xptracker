"""Recent snapshots exclude older evidence and never reset full diagnostics."""
import json,tempfile,unittest,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from ocr_evidence import OcrEvidence
from resource_monitor import ResourceMonitor
from performance_stats import PerformanceStats
from evidence_snapshot import export_snapshot,prepare_snapshot,write_snapshot,NoRecentEvidence
from diagnostic_ui import DiagnosticActions

NOW=datetime(2026,12,3,11,20,tzinfo=timezone.utc)

class EvidenceSnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.folder=Path(tmp.name)
        self.evidence=OcrEvidence();self.monitor=ResourceMonitor(True);self.stats=PerformanceStats()
        self.row=np.zeros((12,100,3),np.uint8)

    def record(self,minutes,text,kind='uncertain:item',**kwargs):
        with patch('ocr_evidence.datetime') as clock:
            clock.now.return_value=NOW-timedelta(minutes=minutes)
            self.evidence.record(self.row,('item',),[],kind,text,**kwargs)

    def resources(self):
        m=self.monitor;s=self.stats
        m.poll(s,{},wall=0,cpu=0,memory=lambda:100,stamp=(NOW-timedelta(minutes=11)).isoformat())
        m.poll(s,{},wall=.5,cpu=.2,memory=lambda:100,stamp=(NOW-timedelta(minutes=10)).isoformat())
        m.poll(s,{},wall=1,cpu=.4,memory=lambda:100,stamp=(NOW-timedelta(minutes=1)).isoformat())

    def test_recent_snapshot_excludes_old_rows_and_lifetime_counters(self):
        self.record(10,'old issue');self.record(1,'new issue')
        self.record(2,'recent accepted','line',accepted_item=('You','Stem',1))
        self.evidence.frame(self.row,None,12);self.resources()
        path,counts=export_snapshot(self.folder,5,self.evidence,self.monitor,{'pitch':12},now=NOW)
        self.assertEqual(counts,{'ocr_rows':2,'resource_samples':1})
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            m=json.loads(z.read('manifest.json'));r=json.loads(z.read('l2-resource-diagnostics.json'))
            self.assertEqual([s['text'] for s in m['samples']],['recent accepted','new issue'])
            self.assertEqual(m['snapshot']['window_minutes'],5)
            self.assertIsNone(m['context']);self.assertNotIn('latest-queued-chat.png',z.namelist())
            self.assertEqual(len(r['recent_spikes']),1);self.assertNotIn('spikes_total',r)
            self.assertNotIn('state_summary',r);self.assertNotIn('old issue',str(m))
        self.assertEqual(self.evidence.count(),(2,1));self.assertEqual(self.monitor.count,2)
        full=self.evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(full) as z:
            self.assertIn('latest-queued-chat.png',z.namelist())
            self.assertEqual(len(json.loads(z.read('manifest.json'))['samples']),3)

    def test_window_bounds_and_refreshed_distinct_claim(self):
        self.record(20,'old accepted','line',accepted_item=('You','Stem',1))
        self.record(5,'edge');self.record(5.01,'outside');self.record(-1,'future')
        self.record(0,'new accepted','line',accepted_item=('You','Stem',1))
        p,_=export_snapshot(self.folder,5,self.evidence,None,{},now=NOW)
        with zipfile.ZipFile(p) as z:
            self.assertEqual([s['text'] for s in json.loads(z.read('manifest.json'))['samples']],['edge','new accepted'])
            self.assertNotIn('l2-resource-diagnostics.json',z.namelist())
        p2,_=export_snapshot(self.folder,15,self.evidence,None,{},now=NOW)
        self.assertNotEqual(p,p2)
        with zipfile.ZipFile(p2) as z:self.assertEqual(len(json.loads(z.read('manifest.json'))['samples']),3)

    def test_resource_only_and_empty_windows(self):
        self.resources()
        p,c=export_snapshot(self.folder,5,None,self.monitor,{},now=NOW)
        self.assertEqual(c,{'ocr_rows':0,'resource_samples':1})
        with zipfile.ZipFile(p) as z:self.assertEqual(json.loads(z.read('manifest.json'))['samples'],[])
        with self.assertRaises(NoRecentEvidence):
            export_snapshot(self.folder,5,None,self.monitor,{},now=NOW+timedelta(hours=1))
        self.assertEqual(len(list(self.folder.iterdir())),1)

    def test_failure_cleans_temp_and_preserves_evidence(self):
        self.record(1,'new')
        with patch('evidence_snapshot.os.replace',side_effect=OSError('disk error')):
            with self.assertRaisesRegex(OSError,'disk error'):
                export_snapshot(self.folder,5,self.evidence,None,{},now=NOW)
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertEqual(self.evidence.count(),(1,0))

    def test_review_shortcut_uses_local_folder_no_picker_and_can_cancel(self):
        a=DiagnosticActions();a.root=Mock();a.snapshot_window=Mock()
        a.snapshot_window.get.return_value='15 minutes';a.ocr_evidence=self.evidence
        a.ocr_evidence_metadata=Mock(return_value={});a.resource_monitor=self.monitor
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('evidence_snapshot.prepare_snapshot',return_value=('frozen',)) as prepare,patch('evidence_snapshot.write_snapshot',return_value=(self.folder/'snapshot.zip',dict(ocr_rows=1,resource_samples=2))) as save,patch('diagnostic_ui.filedialog.asksaveasfilename') as picker,patch('diagnostic_ui.threading.Thread') as thread:
            a.export_evidence_snapshot()
            prepare.assert_called_once_with(15,self.evidence,self.monitor,{})
            save.assert_not_called();info.assert_not_called();picker.assert_not_called()
            thread.call_args.kwargs['target']()
            save.assert_called_once_with(self.folder,('frozen',))
            info.assert_not_called()
            a.root.after.call_args.args[1]()
            info.assert_called_once()
            self.assertFalse(a.diagnostic_export_busy)
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=False),patch('evidence_snapshot.prepare_snapshot') as prepare:
            a.export_evidence_snapshot();prepare.assert_not_called()

    def test_prepared_snapshot_freezes_window_before_worker_runs(self):
        self.record(1,'original');self.resources()
        prepared=prepare_snapshot(5,self.evidence,self.monitor,{},now=NOW)
        self.record(0,'later');self.monitor.samples.clear()
        path,counts=write_snapshot(self.folder,prepared)
        self.assertEqual(counts,dict(ocr_rows=1,resource_samples=1))
        with zipfile.ZipFile(path) as z:
            self.assertEqual([s['text'] for s in json.loads(z.read('manifest.json'))['samples']],['original'])

    def test_window_summary_weights_actual_intervals_and_excludes_old_peaks(self):
        self.monitor.samples.extend([
            dict(at=(NOW-timedelta(minutes=10)).isoformat(),interval_ms=1000,cpu_core_pct=99,ram_bytes=999,state='tracking'),
            dict(at=(NOW-timedelta(minutes=2)).isoformat(),interval_ms=500,cpu_core_pct=40,ram_bytes=100,state='tracking'),
            dict(at=(NOW-timedelta(minutes=1)).isoformat(),interval_ms=1500,cpu_core_pct=10,ram_bytes=200,state='idle'),
        ])
        path,_=export_snapshot(self.folder,5,None,self.monitor,{},now=NOW)
        with zipfile.ZipFile(path) as z:
            report=json.loads(z.read('l2-resource-diagnostics.json'))
        s=report['window_summary']
        self.assertEqual(s['observed_interval_seconds'],2)
        self.assertEqual(s['average_cpu_core_pct'],17.5)
        self.assertEqual(s['peak_cpu_core_pct'],40)
        self.assertEqual(s['peak_ram_bytes'],200)
        self.assertEqual(s['by_endpoint_state']['tracking']['average_cpu_core_pct'],40)
        self.assertEqual(s['by_endpoint_state']['idle']['average_cpu_core_pct'],10)
        self.assertNotIn('state_summary',report)

    def test_summary_empty_or_invalid_intervals_does_not_invent_values(self):
        from evidence_snapshot import summarize_samples
        for rows in ([],[dict(interval_ms=0,cpu_core_pct=10,ram_bytes=100)],
                    [dict(interval_ms=500,cpu_core_pct=float('nan'),ram_bytes=100)]):
            result=summarize_samples(rows)
            self.assertEqual(result['observed_interval_seconds'],0)
            self.assertIsNone(result['average_cpu_core_pct'])
            self.assertIsNone(result['peak_cpu_core_pct'])
            self.assertEqual(result['by_endpoint_state'],{})

    def test_snapshot_delay_and_spike_counts_use_only_rounded_retained_samples(self):
        self.monitor.samples.extend([
            dict(at=(NOW-timedelta(minutes=10)).isoformat(),interval_ms=9000,cpu_core_pct=99,ram_bytes=999,state='tracking'),
            dict(at=(NOW-timedelta(minutes=2)).isoformat(),interval_ms=1000,cpu_core_pct=30,ram_bytes=100,state='tracking'),
            dict(at=(NOW-timedelta(minutes=1)).isoformat(),interval_ms=1500,cpu_core_pct=29.99,ram_bytes=200,state='mixed'),
        ])
        path,_=export_snapshot(self.folder,5,None,self.monitor,{},now=NOW)
        with zipfile.ZipFile(path) as z:
            report=json.loads(z.read('l2-resource-diagnostics.json'))
        summary=report['window_summary']
        self.assertEqual(summary['longest_interval_ms'],1500)
        self.assertEqual(summary['rounded_delayed_intervals'],1)
        self.assertEqual(summary['rounded_spike_intervals'],1)
        self.assertEqual(summary['peak_ram_bytes'],200)
        self.assertIn('mixed',summary['by_endpoint_state'])
        self.assertEqual(report['retained_event_counts'],dict(spikes=0,delays=0,ram_jumps=0))


    def test_window_interval_classification_matches_recorder_and_keeps_endpoint_summary(self):
        m=self.monitor;s=self.stats
        for wall,cpu,state in ((0,0,'tracking'),(1,.1,'tracking'),(2,.5,'paused'),(4,.7,'paused'),(5,.9,'tracking')):
            m.poll(s,dict(state=state),wall=wall,cpu=cpu,memory=lambda:100,
                   stamp=(NOW-timedelta(seconds=10-wall)).isoformat())
        self.assertEqual([r['interval_state'] for r in m.samples],['tracking','mixed','paused','mixed'])
        p,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(p) as z:
            summary=json.loads(z.read('l2-resource-diagnostics.json'))['window_summary']
        for state,expected in m.report()['state_summary'].items():
            observed=summary['by_interval_state'][state]
            self.assertEqual(observed['samples'],expected['samples'])
            self.assertEqual(observed['observed_interval_seconds'],expected['observed_seconds'])
            self.assertEqual(observed['average_cpu_core_pct'],expected['average_cpu_core_pct'])
        self.assertEqual(summary['by_interval_state']['mixed']['samples'],2)
        self.assertEqual(summary['by_endpoint_state']['paused']['samples'],2)

    def test_missing_interval_classification_is_unknown_not_inferred(self):
        from evidence_snapshot import summarize_samples
        rows=[dict(interval_ms=1000,cpu_core_pct=10,state='tracking'),
              dict(interval_ms=1000,cpu_core_pct=30,state='paused',interval_state='invalid')]
        summary=summarize_samples(rows)
        self.assertEqual(summary['by_interval_state'],{'unknown':dict(samples=2,observed_interval_seconds=2,average_cpu_core_pct=20)})
        self.assertEqual(set(summary['by_endpoint_state']),{'tracking','paused'})

    def test_window_summary_is_deferred_to_worker_without_mutating_prepared_report(self):
        from evidence_snapshot import summarize_samples
        self.resources()
        with patch('evidence_snapshot.summarize_samples',wraps=summarize_samples) as summarize:
            prepared=prepare_snapshot(5,None,self.monitor,{},now=NOW)
            summarize.assert_not_called()
            resources=prepared[3]
            self.assertNotIn('window_summary',resources)
            self.monitor.samples.clear()
            p,_=write_snapshot(self.folder,prepared)
            summarize.assert_called_once_with(resources['samples'])
            self.assertNotIn('window_summary',resources)
        with zipfile.ZipFile(p) as z:
            summary=json.loads(z.read('l2-resource-diagnostics.json'))['window_summary']
        self.assertEqual(summary['observed_interval_seconds'],.5)
        self.assertEqual(summary['average_cpu_core_pct'],40)


    def test_unrounded_threshold_classifications_match_lifetime_counts(self):
        m=self.monitor;s=self.stats
        # Both CPU percentages round to 30.00 and both durations round
        # to 1000.0 ms, yet only the second crosses either threshold.
        m.poll(s,{},wall=0,cpu=0,memory=lambda:100)
        a=m.poll(s,{},wall=.99998,cpu=.99998*.29998,memory=lambda:100,stamp=(NOW-timedelta(seconds=2)).isoformat())
        b=m.poll(s,{},wall=2.00002,cpu=.99998*.29998+1.00004*.30002,memory=lambda:100,stamp=(NOW-timedelta(seconds=1)).isoformat())
        self.assertEqual([a['cpu_core_pct'],b['cpu_core_pct']],[30.,30.])
        self.assertEqual([a['interval_ms'],b['interval_ms']],[1000.,1000.])
        self.assertEqual([a['cpu_spike'],b['cpu_spike']],[False,True])
        self.assertEqual([a['sampling_delayed'],b['sampling_delayed']],[False,True])
        path,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(path) as z:
            summary=json.loads(z.read('l2-resource-diagnostics.json'))['window_summary']
        exact=summary['exact_threshold_counts']
        self.assertEqual(exact['cpu_spikes'],m.report()['spikes_total'])
        self.assertEqual(exact['sampling_delays'],m.report()['delayed_samples'])
        self.assertEqual(exact['cpu_spikes'],1)
        self.assertEqual(exact['sampling_delays'],1)
        self.assertEqual(exact['valid_intervals'],2)
        self.assertEqual(exact['spike_classified_intervals'],2)
        self.assertEqual(exact['delay_classified_intervals'],2)
        self.assertEqual(summary['rounded_spike_intervals'],2)
        self.assertEqual(summary['rounded_delayed_intervals'],0)

    def test_exact_threshold_coverage_excludes_missing_and_nonboolean_flags(self):
        from evidence_snapshot import summarize_samples
        rows=[dict(interval_ms=500,cpu_core_pct=30,cpu_spike=False,sampling_delayed=False),
              dict(interval_ms=1000,cpu_core_pct=30),
              dict(interval_ms=1500,cpu_core_pct=40,cpu_spike=True,sampling_delayed=1),
              dict(interval_ms=1000,cpu_core_pct=20,cpu_spike='true',sampling_delayed=True),
              dict(interval_ms=0,cpu_core_pct=50,cpu_spike=True,sampling_delayed=True)]
        summary=summarize_samples(rows)
        exact=summary['exact_threshold_counts']
        self.assertEqual(exact['valid_intervals'],4)
        self.assertEqual(exact['spike_classified_intervals'],2)
        self.assertEqual(exact['delay_classified_intervals'],2)
        self.assertEqual(exact['cpu_spikes'],1)
        self.assertEqual(exact['sampling_delays'],1)
        empty=summarize_samples([])['exact_threshold_counts']
        self.assertEqual(empty['valid_intervals'],0)
        self.assertEqual(empty['spike_classified_intervals'],0)
        self.assertEqual(empty['delay_classified_intervals'],0)

    def test_ram_jump_classifications_survive_detail_eviction_and_missing_memory(self):
        from resource_monitor import RAM_JUMP_BYTES
        with patch('resource_monitor.RAM_JUMP_LIMIT',2):
            m=ResourceMonitor(True)
        s=self.stats
        values=(100,100,100+RAM_JUMP_BYTES,100,100+RAM_JUMP_BYTES,
                100,100+RAM_JUMP_BYTES,None,100+4*RAM_JUMP_BYTES)
        for i,ram in enumerate(values):
            m.poll(s,{},wall=i,cpu=i*.1,memory=lambda:ram,
                   stamp=(NOW-timedelta(seconds=10-i)).isoformat())
        self.assertEqual([r['ram_jump'] for r in m.samples],
                         [None,True,False,True,False,True,None,None])
        self.assertEqual(m.ram_jump_count,3)
        p,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(p) as z:
            report=json.loads(z.read('l2-resource-diagnostics.json'))
        exact=report['window_summary']['exact_threshold_counts']
        self.assertEqual(exact['ram_jumps'],3)
        self.assertEqual(exact['ram_jump_classified_intervals'],5)
        self.assertEqual(exact['valid_intervals'],8)
        self.assertEqual(report['retained_event_counts']['ram_jumps'],2)

    def test_ram_jump_classification_does_not_bridge_recording_gap(self):
        from resource_monitor import RAM_JUMP_BYTES
        m=self.monitor;s=self.stats
        def tick(w,r):return m.poll(s,{},wall=w,cpu=w*.1,memory=lambda:r)
        tick(0,100);first=tick(1,100)
        self.assertIsNone(first['ram_jump'])
        self.assertFalse(tick(2,100+RAM_JUMP_BYTES-1)['ram_jump'])
        m.enable(False);m.enable(True)
        tick(10,100)
        self.assertIsNone(tick(11,100+4*RAM_JUMP_BYTES)['ram_jump'])
        self.assertTrue(tick(12,100+5*RAM_JUMP_BYTES)['ram_jump'])
        self.assertEqual(m.ram_jump_count,1)

    def test_legacy_and_malformed_ram_flags_do_not_imply_no_jump(self):
        from evidence_snapshot import summarize_samples
        rows=[dict(interval_ms=500,cpu_core_pct=10,ram_jump=flag)
              for flag in (True,False,None,1,'true')]
        rows.append(dict(interval_ms=500,cpu_core_pct=10))
        exact=summarize_samples(rows)['exact_threshold_counts']
        self.assertEqual(exact['ram_jumps'],1)
        self.assertEqual(exact['ram_jump_classified_intervals'],2)
        self.assertEqual(exact['valid_intervals'],6)

    def test_recent_ocr_activity_counts_are_window_local_and_coverage_aware(self):
        from resource_monitor import OCR_ACTIVITY
        from evidence_snapshot import summarize_samples
        m=self.monitor;s=self.stats
        s.record('vital_ocr_call',.1)
        for i in range(4):
            if i:s.record('vital_ocr_call',.1)
            if i==2:s.record('chat_ocr_call',.2,failed=True)
            m.poll(s,{},wall=i,cpu=i*.1,memory=lambda:100,
                   stamp=(NOW-timedelta(minutes=10 if i<2 else 1)).isoformat())
        path,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(path) as z:report=json.loads(z.read('l2-resource-diagnostics.json'))
        self.assertEqual(report['ocr_activity_columns'],list(OCR_ACTIVITY))
        actual=report['window_summary']['ocr_activity']
        self.assertEqual(actual['completed'],dict(chat_ocr_call=1,vital_ocr_call=2,vital_ocr=0,player_status_worker=0))
        self.assertEqual(actual['classified_intervals'],dict.fromkeys(OCR_ACTIVITY,2))
        legacy=summarize_samples([dict(interval_ms=500,cpu_core_pct=1),dict(interval_ms=500,cpu_core_pct=1,ocr_completed=[None,1,True,-1])])['ocr_activity']
        self.assertEqual(legacy['completed'],dict(chat_ocr_call=0,vital_ocr_call=1,vital_ocr=0,player_status_worker=0))
        self.assertEqual(legacy['classified_intervals'],dict(chat_ocr_call=0,vital_ocr_call=1,vital_ocr=0,player_status_worker=0))

    def test_window_working_set_summary_excludes_older_and_invalid_endpoints(self):
        from evidence_snapshot import summarize_samples
        m=self.monitor
        for i,(minutes,ram) in enumerate(((10,999),(4,200),(3,None),(2,100),(1,300))):
            m.samples.append(dict(at=(NOW-timedelta(minutes=minutes)).isoformat(),interval_ms=500,cpu_core_pct=10,ram_bytes=ram))
        m.samples.append(dict(at=NOW.isoformat(),interval_ms=0,cpu_core_pct=10,ram_bytes=9999))
        path,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(path) as z:
            result=json.loads(z.read('l2-resource-diagnostics.json'))['window_summary']['working_set_summary']
        self.assertEqual(result['valid_readings'],3)
        self.assertEqual(result['missing_readings'],1)
        self.assertEqual((result['first_bytes'],result['last_bytes'],result['min_bytes'],result['max_bytes']),(200,300,100,300))
        self.assertEqual(result['net_change_bytes'],100)
        for rows in ([],[dict(interval_ms=500,cpu_core_pct=10,ram_bytes=True)],[dict(interval_ms=500,cpu_core_pct=10,ram_bytes=0)]):
            self.assertIsNone(summarize_samples(rows)['working_set_summary']['net_change_bytes'])

    def test_recent_vital_outcomes_are_window_local_with_explicit_coverage(self):
        from performance_stats import VITAL_ACTIVITY
        from evidence_snapshot import summarize_samples
        m=self.monitor;s=self.stats
        for i in range(4):
            s.record_vital_conflict(2) if i<2 else s.record_vital_outcome('alternate_consensus')
            m.poll(s,{},wall=i,cpu=i*.1,memory=lambda:100,
                   stamp=(NOW-timedelta(minutes=10 if i<2 else 1)).isoformat())
        path,_=export_snapshot(self.folder,5,None,m,{},now=NOW)
        with zipfile.ZipFile(path) as z:report=json.loads(z.read('l2-resource-diagnostics.json'))
        self.assertEqual(report['vital_activity_columns'],list(VITAL_ACTIVITY))
        activity=report['window_summary']['vital_activity']
        expected=dict.fromkeys(VITAL_ACTIVITY,0);expected['alternate_consensus']=2
        self.assertEqual(activity['completed'],expected)
        self.assertEqual(activity['classified_intervals'],dict.fromkeys(VITAL_ACTIVITY,2))
        rows=[dict(interval_ms=500,cpu_core_pct=10),dict(interval_ms=500,cpu_core_pct=10,vital_activity=[None,1,True,-1,0,0,3,2])]
        partial=summarize_samples(rows)['vital_activity']
        self.assertEqual(list(partial['classified_intervals'].values()),[0,1,0,0,1,1,1,1])
        self.assertEqual(list(partial['completed'].values()),[0,1,0,0,0,0,3,2])


    def test_vital_only_snapshot_filters_recording_times_and_freezes_masks(self):
        from vital_monitor import VitalMonitor
        from test_vital_digits import sample
        vital=VitalMonitor()
        pair,_,rgb=sample(0);gray=rgb[:,:,0].copy()
        full=np.zeros((10,153,3),np.uint8);full[:]=(180,20,20)
        with patch('vital_monitor.datetime') as clock:
            clock.now.return_value=NOW-timedelta(minutes=10)
            vital.record_fill_control('hp',full,pair,1.,gray.shape,gray.tobytes(),10.)
            clock.now.return_value=NOW-timedelta(minutes=1)
            empty=np.zeros_like(full)
            self.assertIsNone(vital.fraction_for('mp',empty))
            vital.record_missing_fill('mp',empty,numeric_bar=rgb)
            vital.record_native_miss('hp',rgb,gray,.2,fill_bar=full)
        report=vital.native_miss_report()
        self.assertEqual(report['success_controls']['hp'][0]['recorded_at'],(NOW-timedelta(minutes=10)).isoformat())
        self.assertEqual(report['history']['hp'][0]['recorded_at'],(NOW-timedelta(minutes=1)).isoformat())
        prepared=prepare_snapshot(5,None,None,{},now=NOW,vital=vital)
        self.assertEqual(prepared[4],dict(ocr_rows=0,resource_samples=0,vital_observations=2))
        vital.clear_native_misses()
        path,counts=write_snapshot(self.folder,prepared)
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            r=json.loads(z.read('l2-vital-evidence.json'))
            self.assertNotIn('success_controls',r)
            self.assertNotIn('l2-resource-diagnostics.json',z.namelist())
            self.assertEqual(r['retained_observations'],2)
            self.assertEqual(r['native_misses']['hp'],report['history']['hp'])
            self.assertEqual(r['missing_fill']['mp'],report['missing_fill_history']['mp'])
            self.assertEqual(json.loads(z.read('manifest.json'))['snapshot']['counts'],counts)

    def test_vital_window_includes_exact_boundaries_only_and_excludes_unknown(self):
        from evidence_snapshot import recent_vitals
        from types import SimpleNamespace
        def row(minutes):return dict(recorded_at=(NOW-timedelta(minutes=minutes)).isoformat(),pair=[1,2])
        source={'history':{'hp':[row(5),row(5.01),row(0),row(-1),{},dict(recorded_at='invalid')]},
                'bars':{'hp':row(0)},'success_controls':{'mp':[row(10)]}}
        def selected(*,predicate):
            return {name:{kind:[r for r in rows if predicate(r)] for kind,rows in bars.items()
                          if any(predicate(r) for r in rows)}
                    for name,bars in source.items() if name!='bars'}
        vital=SimpleNamespace(native_observation_history=selected)
        report=recent_vitals(vital,NOW-timedelta(minutes=5),NOW)
        self.assertEqual(report['native_misses']['hp'],[row(5),row(0)])
        self.assertEqual(report['retained_observations'],2)
        self.assertNotIn('success_controls',report)
        self.assertIsNone(recent_vitals(vital,NOW+timedelta(minutes=2),NOW+timedelta(minutes=3)))

    def test_snapshot_ui_passes_vital_monitor_to_preparation(self):
        from types import SimpleNamespace
        a=DiagnosticActions();a.root=Mock();a.snapshot_window=Mock()
        a.snapshot_window.get.return_value='5 minutes';a.ocr_evidence=None
        vital=Mock();a.player=SimpleNamespace(vital_monitor=vital)
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('evidence_snapshot.prepare_snapshot',return_value=('prepared',)) as prepare,patch.object(a,'start_diagnostic_export') as start:
            a.export_evidence_snapshot()
            prepare.assert_called_once_with(5,None,None,{},vital=vital)
            start.assert_called_once()


    def test_persistent_missing_fill_reobserved_without_rebuilding_masks(self):
        from vital_monitor import VitalMonitor,MISS_OBSERVATION_REFRESH
        from vitals import fill_colour_evidence
        vital=VitalMonitor()
        bar=np.zeros((10,153,3),np.uint8)
        numeric=np.zeros((12,100,3),np.uint8)
        with patch('vital_monitor.datetime') as clock,patch('vital_monitor.fill_colour_evidence',wraps=fill_colour_evidence) as build:
            clock.now.return_value=NOW-timedelta(minutes=10)
            vital.fraction_for('mp',bar)
            vital.record_missing_fill('mp',bar,numeric_bar=numeric,now=10.)
            clock.now.return_value=NOW-timedelta(seconds=1)
            vital.record_missing_fill('mp',bar,numeric_bar=numeric,now=10.+MISS_OBSERVATION_REFRESH-.01)
            build.assert_called_once()
            with self.assertRaises(NoRecentEvidence):
                prepare_snapshot(5,None,None,{},now=NOW,vital=vital)
            vital.record_missing_fill('mp',bar,numeric_bar=numeric,now=10.+MISS_OBSERVATION_REFRESH)
            build.assert_called_once()
        path,counts=export_snapshot(self.folder,5,None,None,{},now=NOW,vital=vital)
        self.assertEqual(counts['vital_observations'],1)
        with zipfile.ZipFile(path) as z:
            evidence=json.loads(z.read('l2-vital-evidence.json'))['missing_fill']['mp'][0]
            self.assertEqual(evidence['recorded_at'],(NOW-timedelta(minutes=10)).isoformat())
            self.assertEqual(evidence['last_observed_at'],(NOW-timedelta(seconds=1)).isoformat())
        # No new accepted frame means no fabricated recent timestamp.
        with self.assertRaises(NoRecentEvidence):
            prepare_snapshot(5,None,None,{},now=NOW+timedelta(minutes=10),vital=vital)

    def test_recent_resource_rows_detach_nested_diagnostic_fields(self):
        from datetime import datetime,timedelta,timezone
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        from evidence_snapshot import recent_resources
        end=datetime(2026,12,6,16,9,tzinfo=timezone.utc)
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100,gui=lambda:(2,3))
        stats.record('chat_ocr_call',.4,cpu=.3)
        monitor.poll(stats,{},wall=1,cpu=.4,memory=lambda:100,gui=lambda:(2,3),stamp=end.isoformat())
        report=recent_resources(monitor,end-timedelta(minutes=5),end,summarize=False)
        report['samples'][0]['ocr_completed'][0]=999
        report['recent_spikes'][0]['top_operations'][0]['cpu_ms']=999
        self.assertEqual(monitor.samples[0]['ocr_completed'][0],1)
        self.assertEqual(monitor.spikes[0]['top_operations'][0]['cpu_ms'],300.)

    def test_recent_chat_selection_detaches_only_selected_entries_without_context(self):
        from copy import deepcopy
        self.record(10,'old issue')
        self.record(1,'new issue')
        self.evidence.frame(self.row,None,12)
        with patch('copy.deepcopy',wraps=deepcopy) as detach:
            prepared=prepare_snapshot(5,self.evidence,None,{},now=NOW)
            copied=detach.call_args_list[0].args[0]
            self.assertEqual([sample[2]['text'] for sample in copied],['new issue'])
            self.assertIsNone(detach.call_args_list[1].args[0])
        prepared[2][0][2]['group'].append('mutation')
        entries,context=self.evidence.retained_entries()
        self.assertEqual([sample[2]['text'] for sample in entries],['old issue','new issue'])
        self.assertNotIn('mutation',entries[1][2]['group'])
        self.assertIsNotNone(context)
        self.assertEqual(self.evidence.count(),(2,0))

    def test_recent_chat_order_uses_actual_timestamp_not_offset_spelling(self):
        self.record(1,'later')
        self.record(2,'earlier')
        # Equivalent aware timestamps may be represented with different
        # offsets. Selection and chronology use the actual instants.
        self.evidence.failures[1][2]['recorded_at']=(NOW-timedelta(minutes=2)).astimezone(
            timezone(timedelta(hours=11))).isoformat()
        self.record(0,'latest')
        prepared=prepare_snapshot(5,self.evidence,None,{},now=NOW)
        self.assertEqual([sample[2]['text'] for sample in prepared[2]],
                         ['earlier','later','latest'])

    def test_vital_snapshot_detaches_only_in_window_history_and_not_latest_aliases(self):
        from vital_monitor import VitalMonitor
        from copy import deepcopy
        vital=VitalMonitor()
        old=dict(recorded_at=(NOW-timedelta(minutes=10)).isoformat(),thresholds=[{'packed_hex':'00'}])
        recent=dict(recorded_at=(NOW-timedelta(minutes=1)).isoformat(),thresholds=[{'packed_hex':'01'}])
        vital.miss_history['hp']['old']=old
        vital.miss_history['hp']['new']=recent
        vital.native_misses['hp']=recent
        vital.missing_fill_history['mp']['old']=old
        with patch.object(vital,'native_miss_report',side_effect=AssertionError('full report copied')),patch(
                'copy.deepcopy',wraps=deepcopy) as detach:
            prepared=prepare_snapshot(5,None,None,{},now=NOW,vital=vital)
            detach.assert_called_once_with([recent])
        report=prepared[5]
        self.assertEqual(report['retained_observations'],1)
        self.assertNotIn('missing_fill',report)
        report['native_misses']['hp'][0]['thresholds'][0]['packed_hex']='changed'
        self.assertEqual(recent['thresholds'][0]['packed_hex'],'01')
        self.assertEqual(vital.native_miss_report()['history']['hp'],[old,recent])

    def test_recent_resources_detaches_shared_nested_data_once(self):
        from evidence_snapshot import recent_resources
        self.resources()
        result=recent_resources(self.monitor,NOW-timedelta(minutes=5),NOW,summarize=False)
        sample=result['samples'][0];spike=result['recent_spikes'][0]
        original=self.monitor.samples[-1]
        self.assertIs(sample['ocr_completed'],spike['ocr_completed'])
        self.assertIsNot(sample['ocr_completed'],original['ocr_completed'])
        original['ocr_completed'][0]=999
        self.assertNotEqual(sample['ocr_completed'][0],999)
        self.assertEqual(result['spike_threshold_core_pct'],30.0)
        self.assertEqual(result['interval_target_ms'],500)
