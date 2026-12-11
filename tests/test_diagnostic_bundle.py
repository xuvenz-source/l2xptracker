"""Combined diagnostics are atomic, bounded and preserve independent exports."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from diagnostic_bundle import export_bundle,prepare_bundle,write_bundle
from diagnostic_ui import DiagnosticActions
from diagnostic_json import write_zip_report
from ocr_evidence import OcrEvidence
from resource_monitor import ResourceMonitor
from performance_stats import PerformanceStats

class DiagnosticBundleTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.folder=Path(temp.name)
        self.evidence=OcrEvidence()
        row=np.zeros((12,100,3),np.uint8)
        self.evidence.record(row,('item',),[],'uncertain:item','fixture')
        self.evidence.frame(row,None,12)
        self.monitor=ResourceMonitor(True);stats=PerformanceStats()
        self.monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100)
        self.monitor.poll(stats,{},wall=.5,cpu=.1,memory=lambda:100)

    def test_full_bundle_contains_all_components_without_duplicate_timeline(self):
        report=dict(performance={'operations':{}},resource_monitor={'old':'duplicate'})
        path,counts=export_bundle(self.folder,self.evidence,self.monitor,{'pitch':12},report)
        self.assertEqual(counts,dict(ocr_rows=1,resource_samples=1))
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'manifest.json','latest-queued-chat.png','row-01/raw.png','l2-tahoma-diagnostics.json','l2-resource-diagnostics.json'})
            manifest=json.loads(z.read('manifest.json'))
            tahoma=json.loads(z.read('l2-tahoma-diagnostics.json'))
            resources=json.loads(z.read('l2-resource-diagnostics.json'))
            self.assertEqual(manifest['bundle']['counts'],counts)
            self.assertEqual(manifest['samples'][0]['text'],'fixture')
            self.assertEqual(manifest['pitch'],12)
            self.assertEqual(resources,self.monitor.report())
            self.assertNotIn('resource_monitor',tahoma)
            self.assertEqual(tahoma['resource_report_file'],'l2-resource-diagnostics.json')
        self.assertEqual(report['resource_monitor'],{'old':'duplicate'})
        self.assertEqual(self.evidence.count(),(1,0))
        full=self.evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(full) as z:self.assertIn('latest-queued-chat.png',z.namelist())

    def test_native_comparison_is_bounded_detached_and_separate_from_ocr(self):
        evidence=OcrEvidence()
        old=np.ones((60,100,3),np.uint8);new=old.copy();new[-1]=9
        evidence.record_native_comparison(old,new,(15,0,True),'tolerated_positive',1)
        evidence.record_native_comparison(old,new,(15,0,True),'unresolved_overlap',None)
        prepared=prepare_bundle(evidence,None,{},dict(performance={}))
        old[:]=0;new[:]=0
        path,counts=write_bundle(self.folder,prepared)
        self.assertEqual(counts['ocr_rows'],0)
        self.assertEqual(counts['native_chat_comparisons'],1)
        from PIL import Image
        import io
        with zipfile.ZipFile(path) as z:
            self.assertEqual(json.loads(z.read('native-chat-comparison.json'))['reason'],'tolerated_positive')
            self.assertEqual(np.asarray(Image.open(io.BytesIO(z.read('native-chat-current.png'))))[-1,0,0],9)
            self.assertNotIn('latest-queued-chat.png',z.namelist())

    def test_aggregate_only_bundle_is_valid_and_explicit(self):
        path,counts=export_bundle(self.folder,None,None,{},dict(performance={}))
        self.assertEqual(counts,dict(ocr_rows=0,resource_samples=0))
        with zipfile.ZipFile(path) as z:
            m=json.loads(z.read('manifest.json'))
            self.assertFalse(m['bundle']['components']['ocr_collection_available'])
            self.assertIsNone(m['bundle']['components']['resource_report'])
            self.assertEqual(m['samples'],[])
            self.assertNotIn('l2-resource-diagnostics.json',z.namelist())

    def test_failed_bundle_write_cleans_partial_file(self):
        with patch('diagnostic_bundle.os.replace',side_effect=OSError('disk')):
            with self.assertRaisesRegex(OSError,'disk'):
                export_bundle(self.folder,self.evidence,self.monitor,{},dict(performance={}))
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertEqual(self.evidence.count(),(1,0))

    def test_streamed_json_matches_report_for_multiple_batches(self):
        report=dict(samples=[{'at':str(i),'text':'é','nested':[1,None,True]} for i in range(300)])
        path=self.folder/'stream.zip'
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
            write_zip_report(z,'report.json',report)
        with zipfile.ZipFile(path) as z:self.assertEqual(json.loads(z.read('report.json')),report)

    def test_ui_confirms_local_export_and_does_not_open_picker(self):
        app=DiagnosticActions();app.root=Mock();app.ocr_evidence=self.evidence;app.resource_monitor=self.monitor
        app.ocr_evidence_metadata=Mock(return_value={'pitch':12})
        app.build_tahoma_report=Mock(return_value={'performance':{}})
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.filedialog.asksaveasfilename') as picker,patch('diagnostic_ui.threading.Thread') as thread:
            app.export_diagnostic_bundle()
            app.build_tahoma_report.assert_called_once_with(include_resources=False)
            self.assertTrue(app.diagnostic_export_busy)
            info.assert_not_called();picker.assert_not_called()
            self.assertFalse(list(self.folder.glob('*.zip')))
            worker=thread.call_args.kwargs['target']
            poll=app.root.after.call_args.args[1]
            poll()
            self.assertTrue(app.diagnostic_export_busy)
            worker()
            info.assert_not_called() # Worker must never call Tk.
            poll()
            self.assertFalse(app.diagnostic_export_busy)
            info.assert_called_once()
            message=info.call_args.args[1]
            self.assertIn('Saved 1 OCR rows and 1 resource samples.\n\n',message)
            self.assertNotIn('\\n',message)
        self.assertEqual(len(list(self.folder.glob('*.zip'))),1)
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=False),patch('diagnostic_bundle.prepare_bundle') as prepare:
            app.export_diagnostic_bundle();prepare.assert_not_called()

    def test_prepared_bundle_does_not_follow_new_live_samples(self):
        prepared=prepare_bundle(self.evidence,self.monitor,{'pitch':12},{'performance':{}})
        self.evidence.record(np.zeros((12,100,3),np.uint8),('item',),[],'uncertain:item','later')
        self.monitor.samples.clear()
        path,counts=write_bundle(self.folder,prepared)
        self.assertEqual(counts,dict(ocr_rows=1,resource_samples=1))
        with zipfile.ZipFile(path) as z:
            self.assertEqual([s['text'] for s in json.loads(z.read('manifest.json'))['samples']],['fixture'])
            self.assertEqual(len(json.loads(z.read('l2-resource-diagnostics.json'))['samples']),1)

    def test_worker_failure_and_duplicate_request_clear_busy_only_on_ui_poll(self):
        app=DiagnosticActions();app.root=Mock()
        writer=Mock(side_effect=OSError('disk unavailable'))
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror') as error,patch('diagnostic_ui.messagebox.showinfo') as info:
            app.start_diagnostic_export('Test','diagnostic_bundle',writer,self.folder,(), 'done')
            worker=thread.call_args.kwargs['target'];poll=app.root.after.call_args.args[1]
            app.start_diagnostic_export('Test','diagnostic_bundle',writer,self.folder,(), 'done')
            thread.assert_called_once();info.assert_called_once()
            worker();error.assert_not_called()
            self.assertTrue(app.diagnostic_export_busy)
            poll();error.assert_called_once()
            self.assertFalse(app.diagnostic_export_busy)
        with patch('diagnostic_ui.threading.Thread',side_effect=RuntimeError('thread unavailable')),patch('diagnostic_ui.messagebox.showerror') as error:
            app.start_diagnostic_export('Test','diagnostic_bundle',writer,self.folder,(), 'done')
            error.assert_called_once()
            self.assertFalse(app.diagnostic_export_busy)

    def test_filesystem_failure_offers_alternate_directory_and_success_clears_recovery(self):
        app=DiagnosticActions();app.root=Mock()
        writer=Mock(side_effect=OSError('disk full'))
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror') as error,patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.evidence_directory',return_value=self.folder) as default,patch('diagnostic_ui.filedialog.askdirectory',side_effect=['',str(self.folder)]) as picker:
            self.assertEqual(app.manual_bundle_directory(),self.folder)
            picker.assert_not_called()
            app.start_diagnostic_export('Test','diagnostic_bundle',writer,self.folder,(), '')
            worker=thread.call_args.kwargs['target'];poll=app.root.after.call_args.args[1]
            worker()
            self.assertFalse(getattr(app,'_diagnostic_choose_folder',False))
            poll()
            self.assertTrue(app._diagnostic_choose_folder)
            self.assertIn('choose another local folder',error.call_args.args[1])
            self.assertFalse(app.diagnostic_export_busy)
            default.reset_mock()
            self.assertIsNone(app.manual_bundle_directory())
            self.assertTrue(app._diagnostic_choose_folder)
            selected=app.manual_bundle_directory()
            self.assertEqual(selected,self.folder)
            default.assert_not_called()
            writer.side_effect=None;writer.return_value=(self.folder/'saved.zip',None)
            app.start_diagnostic_export('Test','diagnostic_bundle',writer,selected,(), '')
            thread.call_args.kwargs['target']()
            app.root.after.call_args.args[1]()
            self.assertFalse(app._diagnostic_choose_folder)
            self.assertEqual(app.manual_bundle_directory(),self.folder)
            self.assertEqual(picker.call_count,2)

    def test_automatic_write_failure_keeps_collection_and_opens_alternate_picker(self):
        app=DiagnosticActions();app.root=Mock()
        app.running=False;app.pending=0;app.diagnostics_enabled=True
        app.ocr_evidence=self.evidence;app.run_id=7
        app.diagnostic_bundle_payload=Mock(return_value=())
        app.ocr_evidence_saved=None
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_bundle.write_bundle',side_effect=OSError('disk full')),patch('diagnostic_ui.messagebox.showwarning'):
            self.assertFalse(app.finalize_diagnostic_collection())
        self.assertTrue(app._diagnostic_save_failed)
        self.assertTrue(app._diagnostic_choose_folder)
        self.assertIs(app.ocr_evidence,self.evidence)
        with patch('diagnostic_ui.filedialog.askdirectory',return_value=str(self.folder)) as picker:
            self.assertEqual(app.manual_bundle_directory(),self.folder)
            picker.assert_called_once()
        path=self.folder/'full.zip'
        app.acknowledge_full_diagnostic_save(path,self.evidence,6)
        self.assertTrue(app._diagnostic_save_failed)
        app.acknowledge_full_diagnostic_save(path,self.evidence,7)
        self.assertFalse(app._diagnostic_save_failed)
        self.assertEqual(app.ocr_evidence_saved,path)

    def test_nonfilesystem_or_unrelated_failure_does_not_redirect_bundle_exports(self):
        for operation,exc in (('diagnostic_bundle',ValueError('invalid payload')),('resource_export',OSError('disk'))):
            app=DiagnosticActions();app.root=Mock()
            with self.subTest(operation=operation),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror') as error:
                app.start_diagnostic_export('Test',operation,Mock(side_effect=exc),self.folder,(), '')
                thread.call_args.kwargs['target']();app.root.after.call_args.args[1]()
                self.assertFalse(getattr(app,'_diagnostic_choose_folder',False))
                self.assertEqual(error.call_args.args[1],str(exc))

    def test_recent_export_failure_preserves_failed_full_save_state(self):
        app=DiagnosticActions();app.root=Mock()
        app._diagnostic_save_failed=True
        writer=Mock(side_effect=OSError('disk full'))
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror'),patch('diagnostic_ui.messagebox.showinfo'):
            app.start_diagnostic_export('Recent','evidence_snapshot',writer,self.folder,(), '')
            thread.call_args.kwargs['target']();app.root.after.call_args.args[1]()
            self.assertTrue(app._diagnostic_choose_folder)
            self.assertTrue(app._diagnostic_save_failed)
            writer.side_effect=None;writer.return_value=(self.folder/'recent.zip',None)
            app.start_diagnostic_export('Recent','evidence_snapshot',writer,self.folder,(), '')
            thread.call_args.kwargs['target']();app.root.after.call_args.args[1]()
            self.assertFalse(app._diagnostic_choose_folder)
            self.assertTrue(app._diagnostic_save_failed)

    def test_dialog_timings_are_distinct_from_preparation_and_writing(self):
        app=DiagnosticActions();app.root=Mock();app.ocr_evidence=self.evidence;app.resource_monitor=self.monitor
        app.ocr_evidence_metadata=Mock(return_value={})
        app.build_tahoma_report=Mock(return_value={'performance':{}})
        stats=PerformanceStats()
        with patch('diagnostic_ui.performance',stats),patch('diagnostic_ui.messagebox.askokcancel',return_value=False):
            app.export_diagnostic_bundle()
        self.assertEqual(stats.operation('diagnostic_bundle_confirm')['calls'],1)
        self.assertEqual(stats.operation('diagnostic_bundle_prepare')['calls'],0)
        with patch('diagnostic_ui.performance',stats),patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.threading.Thread') as thread:
            app.export_diagnostic_bundle()
            self.assertEqual(stats.operation('diagnostic_bundle_confirm')['calls'],2)
            self.assertEqual(stats.operation('diagnostic_bundle_prepare')['calls'],1)
            self.assertEqual(stats.operation('diagnostic_bundle')['calls'],0)
            thread.call_args.kwargs['target']()
            self.assertEqual(stats.operation('diagnostic_bundle')['calls'],1)
            self.assertEqual(stats.operation('diagnostic_export_complete_dialog')['calls'],0)
            app.root.after.call_args.args[1]()
            self.assertEqual(stats.operation('diagnostic_export_complete_dialog')['calls'],1)

    def test_close_and_update_block_only_while_export_is_pending(self):
        from tracker import App
        from update_ui import UpdateUI
        app=DiagnosticActions();app.root=Mock()
        app.root.grab_current.return_value=None
        app.root.winfo_children.return_value=[]
        app.running=False;app.pending=0;app.selecting=False;app.closing=False;app.update_busy=False
        app.save_session=Mock(return_value=True);app.hud=None
        app.save_resource_diagnostics=Mock()
        updater=UpdateUI.__new__(UpdateUI);updater.app=app
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            app.start_diagnostic_export('Test','diagnostic_bundle',Mock(return_value=(self.folder/'test.zip',None)),self.folder,(), '')
            self.assertFalse(updater.idle())
            self.assertFalse(App.close(app))
            app.save_session.assert_not_called()
            app.root.destroy.assert_not_called()
            thread.call_args.kwargs['target']()
            self.assertFalse(updater.idle())
            app.root.after.call_args.args[1]()
            self.assertTrue(updater.idle())
            self.assertTrue(App.close(app))
            app.save_session.assert_called_once()
            app.root.destroy.assert_called_once()

    def test_export_rechecks_lifecycle_after_confirmation_before_preparing_payload(self):
        for method,module in (('export_diagnostic_bundle','diagnostic_bundle.prepare_bundle'),('export_evidence_snapshot','evidence_snapshot.prepare_snapshot')):
            for state in ('closing','update_busy','diagnostic_export_busy'):
                with self.subTest(method=method,state=state):
                    app=DiagnosticActions();app.root=Mock()
                    app.snapshot_window=Mock();app.snapshot_window.get.return_value='5 minutes'
                    app.build_tahoma_report=Mock()
                    def confirm(*args,**kwargs):
                        setattr(app,state,True)
                        return True
                    with patch('diagnostic_ui.messagebox.askokcancel',side_effect=confirm),patch('diagnostic_ui.messagebox.showinfo'),patch(module) as prepare,patch('diagnostic_ui.threading.Thread') as worker:
                        getattr(app,method)()
                    prepare.assert_not_called();worker.assert_not_called()
                    app.build_tahoma_report.assert_not_called()

    def test_status_and_completion_display_failures_do_not_strand_worker(self):
        app=DiagnosticActions();app.root=Mock()
        app.diagnostic_export_status=Mock()
        app.diagnostic_export_status.set.side_effect=RuntimeError('status failed')
        task=Mock(return_value='saved')
        complete=Mock(side_effect=RuntimeError('dialog failed'))
        with patch('diagnostic_ui.threading.Thread') as thread:
            self.assertTrue(app.start_diagnostic_task('Test','diagnostic_bundle',task,complete,'Saving'))
            poll=app.root.after.call_args.args[1]
            thread.call_args.kwargs['target']()
            poll();poll()
        self.assertFalse(app.diagnostic_export_busy)
        self.assertIsNone(app._diagnostic_poll)
        task.assert_called_once();complete.assert_called_once_with('saved')

    def test_initial_poll_failure_prevents_writer_launch(self):
        app=DiagnosticActions();app.root=Mock()
        app.root.after.side_effect=RuntimeError('schedule unavailable')
        with patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showerror') as error:
            self.assertFalse(app.start_diagnostic_task('Test','diagnostic_bundle',Mock(),Mock(),'Saving'))
        thread.assert_not_called()
        error.assert_called_once()
        self.assertFalse(app.diagnostic_export_busy)
        self.assertIsNone(app._diagnostic_poll)

    def test_reschedule_failure_recovers_on_heartbeat_without_duplicate_completion(self):
        app=DiagnosticActions();app.root=Mock()
        task=Mock(return_value='saved');complete=Mock()
        with patch('diagnostic_ui.threading.Thread') as thread:
            self.assertTrue(app.start_diagnostic_task('Test','diagnostic_bundle',task,complete,'Saving'))
            poll=app.root.after.call_args.args[1]
            app.root.after.side_effect=RuntimeError('temporary schedule failure')
            poll()
            self.assertTrue(app.diagnostic_export_busy)
            self.assertIs(app._diagnostic_poll_recovery,poll)
            app.recover_diagnostic_poll() # writer still pending
            self.assertTrue(app.diagnostic_export_busy)
            thread.call_args.kwargs['target']()
            app.recover_diagnostic_poll()
            app.recover_diagnostic_poll();poll()
        self.assertFalse(app.diagnostic_export_busy)
        self.assertIsNone(app._diagnostic_poll_recovery)
        task.assert_called_once();complete.assert_called_once_with('saved')

    def test_stale_poll_after_worker_start_failure_cannot_finish_next_operation(self):
        app=DiagnosticActions();app.root=Mock()
        with patch('diagnostic_ui.threading.Thread',side_effect=RuntimeError('thread failed')),patch('diagnostic_ui.messagebox.showerror'):
            self.assertFalse(app.start_diagnostic_task('Old','diagnostic_bundle',Mock(),Mock(),'Saving'))
            stale=app.root.after.call_args.args[1]
        complete=Mock()
        with patch('diagnostic_ui.threading.Thread') as thread:
            self.assertTrue(app.start_diagnostic_task('New','diagnostic_bundle',lambda:'new',complete,'Saving'))
            poll=app.root.after.call_args.args[1]
            before=app.root.after.call_count
            stale()
            self.assertEqual(app.root.after.call_count,before)
            self.assertTrue(app.diagnostic_export_busy)
            thread.call_args.kwargs['target']();poll()
        complete.assert_called_once_with('new')
        self.assertFalse(app.diagnostic_export_busy)

    def test_retained_evidence_metadata_is_detached_without_copying_pixels(self):
        row=np.zeros((12,100,3),np.uint8)
        self.evidence.record(row,('item',),[(b'fixture','read',True)],'uncertain:item','wrapped',
                             pass_locations=[(1,2)],failed_attempts=[(2,3,'timeout')])
        self.evidence.frame(row,(12,0,True),12)
        first,context=self.evidence.retained_entries()
        other,other_context=self.evidence.retained_entries()
        self.assertIs(first[-1][0],other[-1][0])
        self.assertIs(first[-1][1][0][0],other[-1][1][0][0])
        self.assertIs(context[0],other_context[0])
        first[-1][2]['failed_attempts'][0]['reason']='changed'
        first[-1][2]['group'].clear()
        context[2]['alignment'][0]=999
        latest,latest_context=self.evidence.retained_entries()
        self.assertEqual(latest[-1][2]['failed_attempts'][0]['reason'],'timeout')
        self.assertEqual(latest[-1][2]['group'],['item'])
        self.assertEqual(latest_context[2]['alignment'],[12,0,True])

    def test_prepared_bundle_freezes_nested_recognition_metadata(self):
        report={'performance':{'operations':{'calls':[1,2]}},
                'resource_monitor':{'duplicate':True}}
        metadata={'colours':{'item':'#00FF00'}}
        prepared=prepare_bundle(self.evidence,self.monitor,metadata,report)
        report['performance']['operations']['calls'].append(3)
        metadata['colours']['item']='#FFFFFF'
        path,_=write_bundle(self.folder,prepared)
        with zipfile.ZipFile(path) as z:
            observed=json.loads(z.read('l2-tahoma-diagnostics.json'))
            self.assertEqual(observed['performance']['operations']['calls'],[1,2])
            self.assertNotIn('resource_monitor',observed)
            manifest=json.loads(z.read('manifest.json'))
            self.assertEqual(manifest['colours']['item'],'#00FF00')

    def test_optional_target_evidence_is_detached_and_replayable(self):
        from target_evidence import TargetEvidence,read_bundle_evidence
        evidence=TargetEvidence()
        frame=np.zeros((30,100,3),np.uint8)
        region=dict(left=2,top=2,width=80,height=14)
        evidence.record('2026-12-08T07:00:01',frame,region)
        prepared=prepare_bundle(self.evidence,self.monitor,{},dict(performance={}),target_evidence=evidence)
        frame.fill(255)
        evidence.record('2026-12-08T07:00:03',frame,region)
        path,counts=write_bundle(self.folder,prepared)
        self.assertEqual(counts['target_samples'],1)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(json.loads(z.read('manifest.json'))['bundle']['components']['target_evidence'],'target-evidence.zip')
        samples=read_bundle_evidence(path)
        self.assertEqual(len(samples),1)
        self.assertEqual(int(samples[0][1].sum()),0)
        self.assertEqual(evidence.count(),2)
