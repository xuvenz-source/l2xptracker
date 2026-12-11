import json,tempfile,unittest,zipfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from preferences import load_diagnostics,save_diagnostics,read_preferences
from diagnostic_ui import DiagnosticActions
from diagnostic_bundle import prepare_bundle
from ocr_evidence import OcrEvidence
from resource_monitor import ResourceMonitor
from target_evidence import TargetEvidence,read_bundle_evidence
from evidence_snapshot import prepare_snapshot,write_snapshot,NoRecentEvidence

class UnifiedDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.app=DiagnosticActions()
        self.app.root=Mock();self.app.running=False;self.app.pending=0
        self.app.diagnostics_enabled=False
        self.app.diagnostics_var=Mock();self.app.diagnostics_var.get.return_value=True
        self.app.resource_summary=Mock();self.app.resource_monitor=ResourceMonitor(False)

    def test_expanded_collection_requires_explicit_consent_and_preserves_rollback(self):
        p=self.folder/'preferences.json'
        p.write_text(json.dumps(dict(resource_monitor_opt_in=True,ocr_evidence_opt_in=True,unrelated=9)))
        self.assertFalse(load_diagnostics(p))
        self.assertTrue(read_preferences(p)['resource_monitor_opt_in'])
        save_diagnostics(True,p)
        self.assertTrue(load_diagnostics(p))
        self.assertEqual(read_preferences(p),dict(resource_monitor_opt_in=True,ocr_evidence_opt_in=True,unrelated=9,diagnostics_opt_in=True))
        save_diagnostics(False,p)
        self.assertFalse(load_diagnostics(p))
        self.assertFalse(read_preferences(p)['ocr_evidence_opt_in'])
        self.assertFalse(read_preferences(p)['resource_monitor_opt_in'])
        with self.assertRaises(ValueError):save_diagnostics(1,p)
        self.assertFalse(load_diagnostics(snapshot={'diagnostics_opt_in':'true'}))

    def test_one_choice_enables_both_session_collectors_and_resource_monitor(self):
        a=self.app
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('preferences.save_diagnostics') as save:
            a.change_diagnostics_preference()
            save.assert_called_once_with(True)
        self.assertTrue(a.diagnostic_collection_requested())
        self.assertTrue(a.diagnostic_collection_requested(target=True))
        self.assertTrue(a.resource_monitor.enabled)
        a.diagnostics_var.get.return_value=False
        with patch('preferences.save_diagnostics') as save:
            a.change_diagnostics_preference()
            save.assert_called_once_with(False)
        self.assertFalse(a.resource_monitor.enabled)
        self.assertFalse(a.diagnostic_collection_requested(target=True))

    def test_cancelled_consent_or_active_session_or_disk_error_preserves_policy(self):
        a=self.app
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=False),patch('preferences.save_diagnostics') as save:
            a.change_diagnostics_preference();save.assert_not_called()
        self.assertFalse(a.diagnostics_enabled)
        a.running=True
        with patch('diagnostic_ui.messagebox.showinfo'),patch('preferences.save_diagnostics') as save:
            a.change_diagnostics_preference();save.assert_not_called()
        a.running=False
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('preferences.save_diagnostics',side_effect=OSError('disk')),patch('diagnostic_ui.messagebox.showwarning'):
            a.change_diagnostics_preference()
        self.assertFalse(a.resource_monitor.enabled)
        a.diagnostics_var.set.assert_called_with(False)

    def test_nested_consent_dialog_rechecks_session_state(self):
        a=self.app
        def start(*args,**kwargs):
            a.running=True;return True
        with patch('diagnostic_ui.messagebox.askokcancel',side_effect=start),patch('preferences.save_diagnostics') as save:
            a.change_diagnostics_preference();save.assert_not_called()
        self.assertFalse(a.diagnostics_enabled)

    def test_automatic_stop_writes_one_full_bundle_and_never_separate_resource_file(self):
        a=self.app;a.diagnostics_enabled=True;a.ocr_evidence=OcrEvidence()
        a.ocr_evidence_metadata=Mock(return_value={})
        a.build_tahoma_report=Mock(return_value={'performance':{}})
        target=TargetEvidence();frame=np.zeros((10,20,3),np.uint8)
        self.assertTrue(target.record('2026-12-09T10:00:00',frame,dict(left=0,top=0,width=20,height=10)))
        a.target_evidence_sampler=Mock();a.target_evidence_sampler.evidence=target
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder):
            self.assertTrue(a.finalize_ocr_evidence())
            a.save_resource_diagnostics()
            self.assertTrue(a.finalize_ocr_evidence())
        files=list(self.folder.iterdir())
        self.assertEqual(len(files),1)
        self.assertEqual(files[0],a.ocr_evidence_saved)
        self.assertEqual(len(read_bundle_evidence(files[0])),1)
        with zipfile.ZipFile(files[0]) as z:self.assertIn('l2-tahoma-diagnostics.json',z.namelist())

    def test_failed_stop_export_is_retryable_and_keeps_evidence(self):
        a=self.app;a.diagnostics_enabled=True;a.ocr_evidence=OcrEvidence()
        a.diagnostic_bundle_payload=Mock(return_value=())
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_bundle.write_bundle',side_effect=OSError('disk')),patch('diagnostic_ui.messagebox.showwarning'):
            self.assertFalse(a.finalize_ocr_evidence())
        self.assertIsNotNone(a.ocr_evidence)
        self.assertFalse(getattr(a,'ocr_evidence_saved',None))

    def test_one_export_routes_selected_range(self):
        a=self.app;a.snapshot_window=Mock();a.export_diagnostic_bundle=Mock();a.export_evidence_snapshot=Mock()
        a.snapshot_window.get.return_value='All retained';a.export_diagnostics()
        a.export_diagnostic_bundle.assert_called_once()
        a.snapshot_window.get.return_value='15 minutes';a.export_diagnostics()
        a.export_evidence_snapshot.assert_called_once()

    def test_invalid_export_range_does_not_silently_export_full_evidence(self):
        a=self.app;a.snapshot_window=Mock(get=Mock(return_value='invalid'))
        a.export_diagnostic_bundle=Mock();a.export_evidence_snapshot=Mock()
        with patch('diagnostic_ui.messagebox.showwarning') as warning:
            a.export_diagnostics()
        warning.assert_called_once()
        a.export_diagnostic_bundle.assert_not_called()
        a.export_evidence_snapshot.assert_not_called()

    def test_export_button_state_matches_worker_and_recovers_after_failure(self):
        a=self.app
        a.diagnostic_export_button=Mock()
        button=a.diagnostic_export_button
        button.winfo_exists.return_value=True;button.instate.return_value=False
        a.diagnostic_export_status=Mock()
        a.diagnostic_export_busy=True
        a.diagnostic_export_state('Saving diagnostics…')
        button.state.assert_called_with(['disabled'])
        a.diagnostic_export_busy=False
        a.diagnostic_export_state('Diagnostic operation failed — retry.')
        button.state.assert_called_with(['!disabled'])
        a.diagnostic_export_status.set.assert_called_with('Diagnostic operation failed — retry.')
        button.state.reset_mock();button.instate.return_value=True
        a.sync_diagnostic_export_control()
        button.state.assert_not_called()
        button.winfo_exists.return_value=False
        a.sync_diagnostic_export_control()
        button.state.assert_not_called()

    def test_worker_completion_reenables_export_before_callback(self):
        a=self.app;a.diagnostic_export_button=Mock()
        button=a.diagnostic_export_button
        button.winfo_exists.return_value=True;button.instate.return_value=False
        complete=Mock()
        with patch('diagnostic_ui.threading.Thread') as thread:
            self.assertTrue(a.start_diagnostic_task('Test','test',lambda:42,complete,'Working'))
            button.state.assert_called_with(['disabled'])
            thread.call_args.kwargs['target']()
            a.root.after.call_args.args[1]()
        self.assertFalse(a.diagnostic_export_busy)
        button.state.assert_called_with(['!disabled'])
        complete.assert_called_once_with(42)

    def test_recent_target_only_bundle_uses_utc_retention_not_local_capture_time(self):
        target=TargetEvidence()
        end=datetime(2026,12,9,12,tzinfo=timezone.utc)
        frame=np.zeros((10,20,3),np.uint8);region=dict(left=0,top=0,width=20,height=10)
        with patch('target_evidence.datetime') as clock:
            clock.now.return_value=end-timedelta(minutes=10)
            self.assertTrue(target.record('2026-12-09T23:00:00',frame,region))
            clock.now.return_value=end-timedelta(minutes=2)
            self.assertTrue(target.record('2026-12-09T22:00:00',frame,region))
        prepared=prepare_snapshot(5,None,None,{},now=end,target_evidence=target)
        path,counts=write_snapshot(self.folder,prepared)
        self.assertEqual(counts,dict(ocr_rows=0,resource_samples=0,target_samples=1))
        self.assertEqual([meta['id'] for meta,_ in read_bundle_evidence(path)],[2])
        self.assertEqual(target.count(),2)
        with self.assertRaises(NoRecentEvidence):
            prepare_snapshot(5,None,None,{},now=end+timedelta(hours=1),target_evidence=target)

    def test_failed_full_save_requires_explicit_discard_and_only_matching_retry_clears_it(self):
        a=self.app;a._diagnostic_save_failed=True;a.run_id=3;a.ocr_evidence=OcrEvidence()
        evidence=a.ocr_evidence
        with patch('diagnostic_ui.messagebox.askyesno',return_value=False) as confirm:
            self.assertFalse(a.diagnostic_session_replacement_allowed())
            confirm.assert_called_once()
        with patch('diagnostic_ui.messagebox.askyesno',return_value=True):
            self.assertTrue(a.diagnostic_session_replacement_allowed())
        self.assertTrue(a._diagnostic_save_failed)
        a.acknowledge_full_diagnostic_save(self.folder/'old.zip',OcrEvidence(),3)
        a.acknowledge_full_diagnostic_save(self.folder/'old.zip',evidence,2)
        self.assertTrue(a._diagnostic_save_failed)
        a.running=True
        a.acknowledge_full_diagnostic_save(self.folder/'live.zip',evidence,3)
        self.assertTrue(a._diagnostic_save_failed)
        a.running=False
        path=self.folder/'saved.zip'
        a.acknowledge_full_diagnostic_save(path,evidence,3)
        self.assertFalse(a._diagnostic_save_failed)
        self.assertEqual(a.ocr_evidence_saved,path)
        with patch('diagnostic_ui.messagebox.askyesno') as confirm:
            self.assertTrue(a.diagnostic_session_replacement_allowed())
            confirm.assert_not_called()

    def test_full_manual_retry_acknowledges_only_after_writer_completes(self):
        a=self.app;a._diagnostic_save_failed=True;a.run_id=3;a.ocr_evidence=OcrEvidence()
        a.ocr_evidence_metadata=Mock(return_value={})
        a.build_tahoma_report=Mock(return_value={'performance':{}})
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch(
                'diagnostic_ui.evidence_directory',return_value=self.folder),patch(
                'diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            a.export_diagnostic_bundle()
            self.assertTrue(a._diagnostic_save_failed)
            worker=thread.call_args.kwargs['target']
            poll=a.root.after.call_args.args[1]
            worker()
            self.assertTrue(a._diagnostic_save_failed)
            poll()
            self.assertFalse(a._diagnostic_save_failed)
            self.assertTrue(a.ocr_evidence_saved.is_file())

    def test_start_and_close_respect_failed_save_guard(self):
        from tracker import App
        a=App.__new__(App);a.running=False;a.pending=0;a.closing=False
        a.root=Mock();a._diagnostic_save_failed=True
        a.diagnostic_session_replacement_allowed=Mock(return_value=False)
        a.save_session=Mock()
        a.start()
        self.assertFalse(a.close())
        self.assertEqual(a.diagnostic_session_replacement_allowed.call_count,2)
        a.save_session.assert_not_called()
        a.root.destroy.assert_not_called()

    def test_full_bundle_counts_vital_history_without_counting_latest_duplicates(self):
        report=dict(vital_native_misses=dict(
            bars={'hp':{'id':1}},missing_fill={'mp':{'id':3}},
            history={'hp':[{'id':1},{'id':2}]},
            missing_fill_history={'mp':[{'id':3}]},
            success_controls={'hp':[{'id':4}],'mp':[{'id':5}]}))
        prepared=prepare_bundle(None,None,{},report)
        from diagnostic_bundle import write_bundle
        path,counts=write_bundle(self.folder,prepared)
        self.assertEqual(counts,dict(ocr_rows=0,resource_samples=0,vital_observations=5))
        with zipfile.ZipFile(path) as z:
            manifest=json.loads(z.read('manifest.json'))['bundle']
            self.assertEqual(manifest['counts'],counts)
            self.assertEqual(manifest['components']['vital_observations'],'l2-tahoma-diagnostics.json')


    def test_unified_manual_retry_can_save_in_alternate_folder(self):
        a=self.app;a._diagnostic_save_failed=True;a.run_id=4;a.ocr_evidence=OcrEvidence()
        a.ocr_evidence_metadata=Mock(return_value={})
        a.build_tahoma_report=Mock(return_value={'performance':{}})
        alternate=self.folder/'alternate';alternate.mkdir()
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch(
                'diagnostic_ui.evidence_directory',side_effect=OSError('read only')),patch(
                'diagnostic_ui.filedialog.askdirectory',return_value=str(alternate)) as picker,patch(
                'diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            a.export_diagnostic_bundle()
            picker.assert_called_once()
            self.assertTrue(a._diagnostic_save_failed)
            thread.call_args.kwargs['target']()
            a.root.after.call_args.args[1]()
            self.assertFalse(a._diagnostic_save_failed)
            self.assertEqual(a.ocr_evidence_saved.parent,alternate)
            self.assertTrue(a.ocr_evidence_saved.is_file())

    def test_existing_read_only_folder_falls_back_and_cancel_does_not_prepare(self):
        a=self.app;a.diagnostic_bundle_payload=Mock()
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch(
                'diagnostic_ui.evidence_directory',return_value=self.folder),patch(
                'tempfile.TemporaryFile',side_effect=PermissionError('read only')),patch(
                'diagnostic_ui.filedialog.askdirectory',return_value='') as picker:
            a.export_diagnostic_bundle()
            picker.assert_called_once()
            a.diagnostic_bundle_payload.assert_not_called()
        self.assertFalse(getattr(a,'diagnostic_export_busy',False))

    def test_fallback_directory_dialog_rechecks_lifecycle_before_preparation(self):
        a=self.app;a.diagnostic_bundle_payload=Mock()
        def choose(*args,**kwargs):
            a.update_busy=True
            return str(self.folder)
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch(
                'diagnostic_ui.evidence_directory',side_effect=OSError('unavailable')),patch(
                'diagnostic_ui.filedialog.askdirectory',side_effect=choose),patch(
                'diagnostic_ui.messagebox.showinfo'):
            a.export_diagnostic_bundle()
            a.diagnostic_bundle_payload.assert_not_called()

    def test_recent_export_uses_alternate_folder_without_changing_full_save_state(self):
        a=self.app;a.snapshot_window=Mock();a.snapshot_window.get.return_value='5 minutes'
        a._diagnostic_save_failed=True
        a.ocr_evidence=OcrEvidence()
        a.ocr_evidence_metadata=Mock(return_value={})
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch(
                'diagnostic_ui.evidence_directory',side_effect=OSError('unavailable')),patch(
                'diagnostic_ui.filedialog.askdirectory',return_value=str(self.folder)),patch(
                'evidence_snapshot.prepare_snapshot',return_value=('frozen',)),patch(
                'evidence_snapshot.write_snapshot',return_value=(self.folder/'recent.zip',dict(ocr_rows=1,resource_samples=0))) as save,patch(
                'diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            a.export_evidence_snapshot()
            thread.call_args.kwargs['target']()
            a.root.after.call_args.args[1]()
            save.assert_called_once_with(self.folder,('frozen',))
            self.assertTrue(a._diagnostic_save_failed)
