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
