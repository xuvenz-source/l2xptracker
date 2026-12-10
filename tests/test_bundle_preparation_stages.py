"""Preparation metrics describe the current detached payload, not an old export."""
import unittest,tempfile,zipfile,json
from pathlib import Path
from unittest.mock import Mock,patch
from diagnostic_ui import DiagnosticActions
from diagnostic_bundle import prepare_bundle,write_bundle

class BundlePreparationTests(unittest.TestCase):
    def test_session_runtime_probe_is_reused_for_metadata(self):
        app=DiagnosticActions()
        with patch('diagnostic_ui.pytesseract.pytesseract.tesseract_cmd','runtime-a'),patch('diagnostic_ui.pytesseract.get_tesseract_version',side_effect=['5.4','5.5']) as probe:
            self.assertEqual(app.check_ocr_runtime(),'5.4')
            self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.4')
            probe.assert_called_once()
            # A new start still performs the existing setup validation.
            self.assertEqual(app.check_ocr_runtime(),'5.5')
            self.assertEqual(app.ocr_evidence_metadata()['tesseract'],'5.5')
            self.assertEqual(probe.call_count,2)

    def test_component_durations_are_detached_in_current_export(self):
        report={'performance':{'calls':1}}
        monitor=Mock(count=1);monitor.report.return_value={'samples':[{'at':'first'}]}
        stages={'metadata_ms':12.34567,'recognition_report_ms':5.0}
        prepared=prepare_bundle(None,monitor,{},report,_ui_stages=stages)
        stages['metadata_ms']=999;report['performance']['calls']=2
        with tempfile.TemporaryDirectory() as root:
            path,counts=write_bundle(Path(root),prepared)
            with zipfile.ZipFile(path) as z:
                info=json.loads(z.read('l2-tahoma-diagnostics.json'))
                timing=info['bundle_preparation']['stages']
                self.assertEqual(timing['metadata_ms'],12.346)
                self.assertEqual(timing['recognition_report_ms'],5.0)
                self.assertEqual(set(timing),{'metadata_ms','recognition_report_ms','chat_snapshot_ms','resource_snapshot_ms','target_snapshot_ms','recognition_copy_ms'})
                self.assertTrue(all(v>=0 for v in timing.values()))
                self.assertEqual(info['performance'],{'calls':1})
                self.assertEqual(counts,{'ocr_rows':0,'resource_samples':1})
                self.assertIsNone(z.testzip())
        self.assertNotIn('bundle_preparation',report)

    def test_ui_payload_records_metadata_and_report_before_detachment(self):
        app=DiagnosticActions();app.ocr_evidence=Mock();app.ocr_evidence.retained_entries.return_value=([],None)
        app.ocr_evidence_metadata=Mock(return_value={'pitch':17})
        app.build_tahoma_report=Mock(return_value={'performance':{}})
        prepared=app.diagnostic_bundle_payload()
        stages=prepared[4]['bundle_preparation']['stages']
        self.assertIn('metadata_ms',stages);self.assertIn('recognition_report_ms',stages)
        app.build_tahoma_report.assert_called_once_with(include_resources=False)
        self.assertEqual(prepared[1]['pitch'],17)

if __name__=='__main__':unittest.main()
