"""Standalone manual diagnostics share the single worker and atomic save path."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from diagnostic_ui import DiagnosticActions
from ocr_evidence import OcrEvidence

class ManualDiagnosticExportTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.app=DiagnosticActions()
        self.app.root=Mock()
        self.app.resource_monitor=Mock(count=1)
        self.app.resource_monitor.report.return_value={'samples':[{'at':'first'}]}
        self.app.build_tahoma_report=Mock(return_value={'performance':{'calls':1}})
        self.app.ocr_evidence=OcrEvidence()
        self.row=np.zeros((12,100,3),np.uint8)
        self.app.ocr_evidence.record(self.row,('item',),[],'uncertain:item','first')
        self.app.ocr_evidence_metadata=Mock(return_value={'colours':{'item':'#00FF00'}})

    def test_standalone_exports_capture_before_worker_and_notify_only_on_poll(self):
        for method,name in (('export_resource_diagnostics','manual-resource.json'),
                            ('export_tahoma_report','manual-tahoma.json'),
                            ('export_ocr_evidence','manual-evidence.zip')):
            with self.subTest(method=method):
                path=self.folder/name
                with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.filedialog.asksaveasfilename',return_value=str(path)),patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.threading.Thread') as thread:
                    getattr(self.app,method)()
                    self.assertTrue(self.app.diagnostic_export_busy)
                    self.assertFalse(path.exists())
                    worker=thread.call_args.kwargs['target']
                    poll=self.app.root.after.call_args.args[1]
                    info.assert_not_called()
                    if method=='export_ocr_evidence':
                        self.app.ocr_evidence.record(self.row,('item',),[],'uncertain:item','later')
                        self.app.ocr_evidence_metadata.return_value['colours']['item']='changed'
                    worker()
                    info.assert_not_called()
                    self.assertTrue(path.exists())
                    poll()
                    self.assertFalse(self.app.diagnostic_export_busy)
                    info.assert_called_once()
                if path.suffix=='.zip':
                    with zipfile.ZipFile(path) as z:
                        self.assertIsNone(z.testzip())
                        manifest=json.loads(z.read('manifest.json'))
                        self.assertEqual(manifest['colours']['item'],'#00FF00')
                        self.assertEqual([s['text'] for s in manifest['samples']],['first'])
                else:
                    self.assertEqual(json.loads(path.read_text()),{'samples':[{'at':'first'}]} if method=='export_resource_diagnostics' else {'performance':{'calls':1}})

    def test_busy_export_rejects_all_manual_entry_points_before_dialog(self):
        self.app.diagnostic_export_busy=True
        with patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.messagebox.askokcancel') as confirm,patch('diagnostic_ui.filedialog.asksaveasfilename') as picker:
            for method in ('export_resource_diagnostics','export_tahoma_report','export_ocr_evidence'):
                getattr(self.app,method)()
            self.assertEqual(info.call_count,3)
            confirm.assert_not_called();picker.assert_not_called()
            self.app.resource_monitor.report.assert_not_called()
            self.app.build_tahoma_report.assert_not_called()

    def test_automatic_resource_destination_stays_serialized(self):
        path=self.folder/'l2-resource-diagnostics.json'
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.filedialog.asksaveasfilename',return_value=str(path)),patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.threading.Thread') as thread:
            self.app.export_resource_diagnostics()
            thread.assert_not_called()
            info.assert_called_once()
        self.assertEqual(json.loads(path.read_text()),{'samples':[{'at':'first'}]})
        self.assertFalse(getattr(self.app,'diagnostic_export_busy',False))

    def test_prepared_evidence_preserves_prior_file_on_publish_failure(self):
        path=self.folder/'existing.zip'
        path.write_bytes(b'previous')
        prepared=self.app.ocr_evidence.prepare_export({})
        with patch('ocr_evidence.os.replace',side_effect=OSError('disk')):
            with self.assertRaisesRegex(OSError,'disk'):
                OcrEvidence.write_prepared(path,prepared)
        self.assertEqual(path.read_bytes(),b'previous')
        self.assertEqual(list(self.folder.iterdir()),[path])

    def test_manual_export_rechecks_busy_state_before_preparing_after_picker(self):
        for method in ('export_resource_diagnostics','export_tahoma_report','export_ocr_evidence'):
            for state in ('closing','update_busy','diagnostic_export_busy'):
                with self.subTest(method=method,state=state):
                    for key in ('closing','update_busy','diagnostic_export_busy'):setattr(self.app,key,False)
                    def choose(**kwargs):
                        setattr(self.app,state,True)
                        return str(self.folder/'not-written')
                    with patch('diagnostic_ui.filedialog.asksaveasfilename',side_effect=choose),patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.messagebox.showinfo'),patch.object(self.app.ocr_evidence,'prepare_export') as prepare,patch('diagnostic_ui.threading.Thread') as thread:
                        getattr(self.app,method)()
                        self.app.resource_monitor.report.assert_not_called()
                        self.app.build_tahoma_report.assert_not_called()
                        prepare.assert_not_called();thread.assert_not_called()

    def test_replaced_evidence_collection_requires_new_consent(self):
        for phase in ('confirmation','picker'):
            with self.subTest(phase=phase):
                old=self.app.ocr_evidence
                def confirm(*args,**kwargs):
                    if phase=='confirmation':self.app.ocr_evidence=OcrEvidence()
                    return True
                def choose(**kwargs):
                    self.app.ocr_evidence=OcrEvidence()
                    return str(self.folder/'not-written.zip')
                with patch('diagnostic_ui.messagebox.askokcancel',side_effect=confirm),patch('diagnostic_ui.filedialog.asksaveasfilename',side_effect=choose) as picker,patch('diagnostic_ui.messagebox.showinfo') as info,patch.object(old,'prepare_export') as prepare,patch('diagnostic_ui.threading.Thread') as thread:
                    getattr(self.app,'export_ocr_evidence')()
                    if phase=='confirmation':picker.assert_not_called()
                    prepare.assert_not_called();thread.assert_not_called()
                    self.app.ocr_evidence_metadata.assert_not_called()
                    self.assertIn('collection changed',info.call_args.args[1])
                self.app.ocr_evidence=old

    def test_metadata_caches_success_per_runtime_command_and_retries_failures(self):
        app=DiagnosticActions()
        with patch('diagnostic_ui.pytesseract.pytesseract.tesseract_cmd','ocr-a'),patch('diagnostic_ui.pytesseract.get_tesseract_version',side_effect=[OSError('unavailable'),'5.4','5.5']) as version:
            self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'unavailable')
            self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.4')
            app.session_pitch=19
            self.assertEqual(app.ocr_evidence_metadata()['pitch'],19)
            self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.4')
            self.assertEqual(version.call_count,2)
            with patch('diagnostic_ui.pytesseract.pytesseract.tesseract_cmd','ocr-b'):
                self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.5')
                self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.5')
            self.assertEqual(version.call_count,3)

    def test_target_export_is_detached_and_requires_same_session(self):
        from types import SimpleNamespace
        from target_evidence import TargetEvidence,read_evidence
        data=TargetEvidence()
        frame=np.zeros((30,100,3),np.uint8)
        region=dict(left=2,top=2,width=80,height=14)
        data.record('2026-12-08T07:00:01',frame,region)
        self.app.target_evidence_sampler=SimpleNamespace(evidence=data)
        path=self.folder/'target.zip'
        with patch('diagnostic_ui.messagebox.askokcancel',return_value=True),patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.filedialog.asksaveasfilename',return_value=str(path)),patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.threading.Thread') as thread:
            self.app.export_target_evidence()
            self.assertTrue(self.app.diagnostic_export_busy)
            frame.fill(255)
            data.record('2026-12-08T07:00:03',frame,region)
            thread.call_args.kwargs['target']()
            self.app.root.after.call_args.args[1]()
            samples=read_evidence(path)
            self.assertEqual(len(samples),1)
            self.assertEqual(int(samples[0][1].sum()),0)
        def confirm(*args,**kwargs):
            self.app.target_evidence_sampler=SimpleNamespace(evidence=TargetEvidence())
            return True
        with patch('diagnostic_ui.messagebox.askokcancel',side_effect=confirm),patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.filedialog.asksaveasfilename') as picker,patch('diagnostic_ui.threading.Thread') as thread:
            self.app.export_target_evidence()
            picker.assert_not_called()
            thread.assert_not_called()
