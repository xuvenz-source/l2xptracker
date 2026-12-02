import json
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from PIL import Image
from ocr_evidence import OcrEvidence
from diagnostic_ui import DiagnosticActions
from updater import install_manifest,switch_install,validate_install
from delta import build_delta,reconstruct
from test_updater import install,NEXT_VERSION
from version import APP_NAME,VERSION,MARKER


class AutomaticEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name).resolve()/'diagnostics'
        self.folder.mkdir()
        self.app=DiagnosticActions()
        self.app.root=Mock()
        self.app.ocr_evidence=OcrEvidence()
        self.app.ocr_evidence_var=Mock()
        self.app.ocr_evidence_var.get.return_value=True
        self.app.ocr_evidence_metadata=Mock(return_value={'pitch':19})
        self.app.running=False
        self.app.pending=0
        self.app.ocr_evidence.record(np.zeros((17,100,3),np.uint8),('adena',),[], 'uncertain:adena','fixture')

    def test_save_after_drain_once(self):
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder):
            self.app.pending=1
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.assertEqual(list(self.folder.iterdir()),[])
            self.app.pending=0
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.assertTrue(self.app.finalize_ocr_evidence())
        paths=list(self.folder.glob('*.zip'))
        self.assertEqual(len(paths),1)
        with zipfile.ZipFile(paths[0]) as z:
            self.assertIsNone(z.testzip())
            manifest=json.loads(z.read('manifest.json'))
            self.assertEqual(manifest['pitch'],19)
            self.assertEqual(manifest['samples'][0]['text'],'fixture')
            self.assertIn('row-01/raw.png',z.namelist())

    def test_disabled_and_empty_collection_do_not_write(self):
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder) as directory:
            self.app.ocr_evidence_var.get.return_value=False
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.app.ocr_evidence_var.get.return_value=True
            self.app.ocr_evidence=OcrEvidence()
            self.assertTrue(self.app.finalize_ocr_evidence())
            directory.assert_not_called()

    def test_failure_retains_evidence_and_removes_partial_zip(self):
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('ocr_evidence.os.replace',side_effect=OSError('disk failure')),patch('diagnostic_ui.messagebox.showwarning') as warning:
            self.assertFalse(self.app.finalize_ocr_evidence())
            warning.assert_called_once()
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertEqual(self.app.ocr_evidence.count(),(1,0))
        self.assertIsNone(getattr(self.app,'ocr_evidence_saved',None))


    def test_opt_in_persists_and_preserves_other_preferences(self):
        from preferences import load_ocr_evidence,save_ocr_evidence,write_preference,read_preferences
        path=Path(self.tmp.name)/'preferences.json'
        self.assertFalse(load_ocr_evidence(path))
        write_preference('update_channel','experimental',path)
        save_ocr_evidence(True,path)
        self.assertTrue(load_ocr_evidence(path))
        self.assertEqual(read_preferences(path)['update_channel'],'experimental')
        save_ocr_evidence(False,path)
        self.assertFalse(load_ocr_evidence(path))
        write_preference('ocr_evidence_opt_in','true',path)
        self.assertFalse(load_ocr_evidence(path))
        with self.assertRaises(ValueError):save_ocr_evidence(1,path)

    def test_skipped_export_reason_distinguishes_late_enable_and_empty_collection(self):
        self.app.ocr_evidence=None
        with patch('diagnostic_ui.evidence_directory') as directory:
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.assertIn('before starting',self.app.ocr_evidence_note)
            self.app.ocr_evidence=OcrEvidence()
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.assertIn('No eligible',self.app.ocr_evidence_note)
            self.app.ocr_evidence_var.get.return_value=False
            self.assertTrue(self.app.finalize_ocr_evidence())
            self.assertIn('disabled at stop',self.app.ocr_evidence_note)
            directory.assert_not_called()

    def test_preference_write_failure_reports_setting_not_persisted(self):
        with patch('diagnostic_ui.save_ocr_evidence',side_effect=OSError('disk failure')) as save,patch('diagnostic_ui.messagebox.showwarning') as warning:
            self.app.change_ocr_evidence_preference()
            save.assert_called_once_with(True)
            warning.assert_called_once()


    def test_context_is_lossless_immutable_and_encoded_only_at_export(self):
        from ocr_evidence import png
        from performance_stats import PerformanceStats
        evidence=self.app.ocr_evidence
        rng=np.random.default_rng(6325)
        first=rng.integers(0,256,(100,200,3),dtype=np.uint8)
        last=rng.integers(0,256,(120,300,3),dtype=np.uint8)[:,::2]
        expected=last.copy()
        alignment=[2,19]
        stats=PerformanceStats()
        with patch('ocr_evidence.performance',stats),patch('ocr_evidence.png',wraps=png) as encode:
            evidence.frame(first,(1,17),17)
            evidence.frame(last,alignment,19)
            # Capture buffers and alignment can be reused by callers.
            last[:]=0;alignment[0]=99
            encode.assert_not_called()
            path=evidence.export_automatic(self.folder,{'pitch':19})
            encode.assert_called_once()
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            actual=np.asarray(Image.open(io.BytesIO(archive.read('latest-queued-chat.png'))))
            np.testing.assert_array_equal(actual,expected)
            manifest=json.loads(archive.read('manifest.json'))
            self.assertEqual(manifest['context']['alignment'],[2,19])
            self.assertEqual(manifest['context']['configured_pitch'],19)
            self.assertEqual(manifest['samples'][0]['text'],'fixture')
        self.assertEqual(stats.report()['operations']['evidence_frame']['calls'],2)
        self.assertEqual(stats.report()['operations']['evidence_export']['calls'],1)

    def test_invalid_or_oversized_context_does_not_replace_valid_snapshot(self):
        evidence=self.app.ocr_evidence
        valid=np.full((20,100,3),17,np.uint8)
        evidence.frame(valid,None,19)
        for invalid in (np.zeros((1001,1000,3),np.uint8),np.zeros((20,100),np.uint8),
                        np.zeros((20,100,4),np.uint8),np.zeros((20,100,3),np.float32),np.zeros((0,100,3),np.uint8)):
            evidence.frame(invalid,None,23)
        path=evidence.export_automatic(self.folder,{'pitch':19})
        with zipfile.ZipFile(path) as archive:
            actual=np.asarray(Image.open(io.BytesIO(archive.read('latest-queued-chat.png'))))
            np.testing.assert_array_equal(actual,valid)
            self.assertEqual(json.loads(archive.read('manifest.json'))['context']['configured_pitch'],19)

    def test_context_encoding_failure_leaves_evidence_and_no_partial_archive(self):
        evidence=self.app.ocr_evidence
        evidence.frame(np.zeros((20,100,3),np.uint8),None,19)
        with patch('ocr_evidence.png',side_effect=OSError('encode failed')):
            with self.assertRaisesRegex(OSError,'encode failed'):
                evidence.export_automatic(self.folder,{'pitch':19})
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertEqual(evidence.count(),(1,0))
        path=evidence.export_automatic(self.folder,{'pitch':19})
        with zipfile.ZipFile(path) as archive:
            self.assertIn('latest-queued-chat.png',archive.namelist())


    def test_accepted_ocr_items_have_independent_bounded_distinct_samples(self):
        evidence=self.app.ocr_evidence
        row=np.zeros((19,100,3),np.uint8)
        for i in range(10):
            evidence.record(row,('item',),[],'line',f'You have obtained Item {i}.',
                            accepted_item=('You',f'Item {i}',1))
        # Refresh an existing claim without evicting other item identities.
        evidence.record(row,('item',),[],'line','updated Item 2',
                        accepted_item=('You','Item 2',1))
        # Different recipients or quantities are distinct claims.
        evidence.record(row,('item',),[],'line','Other has obtained 2 Item 2.',
                        accepted_item=('Other','Item 2',2))
        for i in range(20):
            evidence.record(row,('xp',),[],'template_line',f'XP {i}')
        self.assertEqual(evidence.count(),(1,12))
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            manifest=json.loads(archive.read('manifest.json'))
            items=[s for s in manifest['samples'] if s.get('sample_class')=='accepted_ocr_item']
            self.assertEqual(len(items),8)
            self.assertEqual([s['text'] for s in items[-2:]],['updated Item 2','Other has obtained 2 Item 2.'])
            self.assertNotIn('You have obtained Item 3.',[s['text'] for s in items])
            self.assertEqual(len(manifest['samples']),13)
            self.assertEqual(manifest['samples'][0]['text'],'fixture')
            self.assertIsNone(archive.testzip())

    def test_configured_pipeline_samples_only_accepted_ocr_items(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_shared_item import rows
        _,row=next(rows())
        evidence=OcrEvidence()
        with patch('tracker.single_ocr',return_value='Hegel has obtained Iron Ore.'):
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False,evidence=evidence))
        self.assertEqual(out,[('line','Hegel has obtained Iron Ore.')])
        with patch('tracker.single_ocr',return_value='Hegel has obtained Iron Cre.'):
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False,evidence=evidence))
        self.assertEqual(out[0][0],'uncertain:item')
        self.assertEqual(evidence.count(),(1,1))
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            samples=json.loads(archive.read('manifest.json'))['samples']
            self.assertEqual(samples[1]['sample_class'],'accepted_ocr_item')
            self.assertEqual(samples[1]['text'],'Hegel has obtained Iron Ore.')
            self.assertEqual(len(samples[1]['passes']),2)
            self.assertNotIn('sample_class',samples[0])


    def test_accepted_ocr_adena_samples_are_bounded_and_independent(self):
        evidence=self.app.ocr_evidence
        row=np.zeros((19,100,3),np.uint8)
        for i in range(1,7):
            evidence.record(row,('adena',),[],'line',f'You have earned {i} Adena.',
                            accepted_adena=('You',i))
        evidence.record(row,('adena',),[],'line','You have obtained 3 Adena.',
                        accepted_adena=('You',3))
        evidence.record(row,('item',),[],'line','You have obtained Iron Ore.',
                        accepted_item=('You','Iron Ore',1))
        for i in range(20):
            evidence.record(row,('xp',),[],'template_line',f'XP {i}')
        self.assertEqual(evidence.count(),(1,9))
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            samples=json.loads(archive.read('manifest.json'))['samples']
            adena=[s for s in samples if s.get('sample_class')=='accepted_ocr_adena']
            self.assertEqual(len(adena),4)
            self.assertEqual(adena[-1]['text'],'You have obtained 3 Adena.')
            self.assertEqual(len([s for s in samples if s.get('sample_class')=='accepted_ocr_item']),1)
            self.assertEqual(len(samples),10)

    def test_configured_pipeline_records_accepted_ocr_adena(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_loot_06325 import rows
        row=next(row for i,_,_,row in rows() if i==3)
        evidence=OcrEvidence()
        with patch('tracker.single_ocr',return_value='You have earned 93 Adena.'):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False,evidence=evidence))
        self.assertEqual(result,[('line','You have earned 93 Adena.')])
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            samples=json.loads(archive.read('manifest.json'))['samples']
            self.assertEqual(samples[0]['sample_class'],'accepted_ocr_adena')
            self.assertEqual(samples[0]['text'],'You have earned 93 Adena.')
            self.assertEqual(len(samples[0]['passes']),2)


    def test_native_adena_samples_are_bounded_and_independent(self):
        evidence=self.app.ocr_evidence
        row=np.zeros((16,100,3),np.uint8)
        for i in range(1,11):
            evidence.record(row,('adena',),[],'template_line',f'You have earned {i} Adena.',
                            accepted_adena=('You',i))
        evidence.record(row,('adena',),[],'template_line','updated amount 3',
                        accepted_adena=('You',3))
        for i in range(20):
            evidence.record(row,('xp',),[],'template_line',f'XP {i}')
        evidence.record(row,('adena',),[],'line','You have obtained 10 Adena.',
                        accepted_adena=('You',10))
        self.assertEqual(evidence.count(),(1,13))
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            samples=json.loads(archive.read('manifest.json'))['samples']
            native=[s for s in samples if s.get('sample_class')=='accepted_native_adena']
            self.assertEqual(len(native),8)
            self.assertEqual(native[-1]['text'],'updated amount 3')
            self.assertEqual(len([s for s in samples if s.get('sample_class')=='accepted_ocr_adena']),1)


    def test_live_pipeline_records_native_adena_without_additional_ocr(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_final_evidence_06317 import rows
        evidence=OcrEvidence()
        row=dict(rows())[8]
        with patch('tracker.single_ocr',side_effect=AssertionError('native path must not add OCR')):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=evidence))
        self.assertEqual(result,[('template_line','You have earned 108 Adena.')])
        path=evidence.export_automatic(self.folder,{})
        with zipfile.ZipFile(path) as archive:
            sample=json.loads(archive.read('manifest.json'))['samples'][0]
            self.assertEqual(sample['sample_class'],'accepted_native_adena')
            self.assertEqual(sample['text'],'You have earned 108 Adena.')
            self.assertEqual(sample['passes'],[])


class DiagnosticsUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name).resolve()
        self.root=self.p/'current'
        self.stage=self.p/'.l2tracker-update-test'
        self.new=self.stage/APP_NAME
        install(self.root,VERSION)
        install(self.new,NEXT_VERSION)
        # Real portable packages contain runtime and OCR files. The delta
        # format reconstructs files, not arbitrary empty directories.
        for root in (self.root,self.new):
            (root/'_internal'/'runtime.dll').write_bytes(b'runtime')
            (root/'ocr'/'engine.exe').write_bytes(b'engine')
        (self.root/'diagnostics').mkdir()
        (self.root/'diagnostics'/'evidence.zip').write_bytes(b'private')
        (self.root/MARKER).write_text(json.dumps(install_manifest(self.root,VERSION)))

    def reserve_target(self):
        (self.new/'diagnostics').mkdir()
        (self.new/MARKER).write_text(json.dumps(install_manifest(self.new,NEXT_VERSION)))

    @patch('updater.BUILD_CHANNEL','stable')
    def test_upgrade_preserves_evidence_and_valid_manifest(self):
        self.reserve_target()
        backup=switch_install(self.root,self.stage,NEXT_VERSION,launch=lambda r:None,channel='stable')
        self.assertEqual((self.root/'diagnostics'/'evidence.zip').read_bytes(),b'private')
        self.assertEqual((backup/'diagnostics'/'evidence.zip').read_bytes(),b'private')
        validate_install(self.root,NEXT_VERSION)

    @patch('updater.BUILD_CHANNEL','stable')
    def test_legacy_target_preserves_sibling_copy(self):
        switch_install(self.root,self.stage,NEXT_VERSION,launch=lambda r:None,channel='stable')
        paths=list(self.p.glob('current.diagnostics-*'))
        self.assertEqual(len(paths),1)
        self.assertEqual((paths[0]/'evidence.zip').read_bytes(),b'private')
        validate_install(self.root,NEXT_VERSION)

    def test_delta_does_not_package_private_data(self):
        self.reserve_target()
        (self.new/'diagnostics'/'private.zip').write_bytes(b'never ship')
        patchfile=self.p/'delta.zip'
        build_delta(self.root,self.new,VERSION,NEXT_VERSION,patchfile)
        with zipfile.ZipFile(patchfile) as z:
            self.assertFalse(any('/diagnostics/' in n for n in z.namelist()))
        rebuilt=reconstruct(patchfile,self.root,self.p/'check',VERSION,NEXT_VERSION)
        self.assertTrue((rebuilt/'diagnostics').is_dir())
        self.assertEqual(list((rebuilt/'diagnostics').iterdir()),[])
        validate_install(rebuilt,NEXT_VERSION)
