"""Offline archive replay with exact OCR pixels, not ground-truth claims."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from PIL import Image
import tracker
import experimental_tahoma
from chat_style import CUSTOM_COLOURS
from ocr_evidence import OcrEvidence
from bundle_06348_1457_chat import cases as accepted_cases
from bundle_06348_1609_chat import cases as final_cases
from replay_diagnostic_zip import replay_archive,strict_ok,compare_outcome


class DiagnosticZipReplayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'original.zip'
        evidence=OcrEvidence()
        _,_,_,native=next(iter(accepted_cases()))
        source,kind,line,row,reads=next(c for c in final_cases() if c[0]==1)
        with patch.object(experimental_tahoma,'ENABLED',True),patch.object(experimental_tahoma,'_active',True):
            with patch('tracker.single_ocr',side_effect=AssertionError('native OCR')):
                self.assertEqual(len(list(tracker.configured_ocr_rows([native],CUSTOM_COLOURS,True,evidence))),1)
            with patch('tracker.single_ocr',side_effect=reads) as ocr:
                self.assertEqual(len(list(tracker.configured_ocr_rows([row],CUSTOM_COLOURS,True,evidence))),1)
                self.assertGreater(ocr.call_count,0)
        evidence.export(self.path,dict(colours=CUSTOM_COLOURS,templates=True))
        with zipfile.ZipFile(self.path) as archive:
            self.manifest=json.loads(archive.read('manifest.json'))
        self.ocr_sample=next(s for s in self.manifest['samples'] if s['passes'])
        self.pass_name=self.ocr_sample['folder']+'/'+self.ocr_sample['passes'][0]['image']

    def rewrite(self,filename,transform):
        target=self.root/filename
        with zipfile.ZipFile(self.path) as old,zipfile.ZipFile(target,'w') as new:
            for name in old.namelist():
                data=transform(name,old.read(name))
                if data is not None:new.writestr(name,data)
        return target

    def test_replays_native_and_ocr_with_exact_recorded_inputs(self):
        before=(experimental_tahoma.ENABLED,experimental_tahoma._active)
        with patch('tracker.pytesseract.image_to_string',side_effect=AssertionError('live OCR')):
            report=replay_archive(self.path,tahoma=True)
        self.assertEqual(report['rows'],2)
        self.assertTrue(strict_ok(report),report)
        self.assertEqual((experimental_tahoma.ENABLED,experimental_tahoma._active),before)
        for row in report['details']:
            self.assertEqual(row['requested_ocr'],row['matched_votes'])
            self.assertEqual(row['unused_votes'],0)
            self.assertIn(row['status'],('same_event','same_review','same_partial'))
            self.assertNotIn('text',row)
        self.assertGreater(sum(r['matched_votes'] for r in report['details']),0)
        text=json.dumps(report)
        for sample in self.manifest['samples']:
            self.assertNotIn(sample['text'],text)

    def test_changed_ocr_pixels_never_reuse_recorded_text(self):
        def change(name,data):
            if name!=self.pass_name:return data
            with Image.open(io.BytesIO(data)) as image:
                image=image.copy()
            image.putpixel((0,0),0 if image.getpixel((0,0)) else 255)
            out=io.BytesIO();image.save(out,format='PNG')
            return out.getvalue()
        report=replay_archive(self.rewrite('changed.zip',change),tahoma=True)
        record=next(r for r in report['details'] if r['row']==self.ocr_sample['folder'])
        self.assertEqual(record['status'],'ocr_input_changed')
        self.assertEqual(record['matched_votes'],0)
        self.assertFalse(strict_ok(report))

    def test_missing_votes_and_resampling_change_fail_closed(self):
        for variant in ('missing','resampling'):
            def change(name,data):
                if name!='manifest.json':return data
                manifest=json.loads(data)
                sample=next(s for s in manifest['samples'] if s['folder']==self.ocr_sample['folder'])
                if variant=='missing':sample['passes']=[]
                else:sample['passes'][0]['nearest']=not sample['passes'][0]['nearest']
                return json.dumps(manifest).encode()
            report=replay_archive(self.rewrite(variant+'.zip',change),tahoma=True)
            record=next(r for r in report['details'] if r['row']==self.ocr_sample['folder'])
            self.assertEqual(record['status'],'missing_recorded_vote' if variant=='missing' else 'ocr_resampling_changed')
            self.assertEqual(record['matched_votes'],0)
            self.assertFalse(strict_ok(report))

    def test_rejects_duplicate_and_traversal_folders_without_extraction(self):
        def change(name,data):
            if name!='manifest.json':return data
            manifest=json.loads(data);manifest['samples'][0]['folder']='../outside'
            return json.dumps(manifest).encode()
        with self.assertRaises(ValueError):
            replay_archive(self.rewrite('traversal.zip',change),tahoma=True)
        target=self.root/'duplicate.zip'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(target,'w') as archive:
                archive.writestr('manifest.json','{}')
                archive.writestr('manifest.json','{}')
        with self.assertRaises(ValueError):replay_archive(target,tahoma=True)
        self.assertFalse((self.root.parent/'outside').exists())

    def test_outcome_classification_distinguishes_recovery_and_regression(self):
        parse=tracker.parse
        old='You have earned 104 Adena.'
        same=[('template_line','You have obtained 104 Adena.')]
        different=[('line','You have earned 105 Adena.')]
        self.assertEqual(compare_outcome('line',old,same,parse),'same_event')
        self.assertEqual(compare_outcome('line',old,different,parse),'accepted_changed')
        self.assertEqual(compare_outcome('line',old,[],parse),'accepted_withheld')
        self.assertEqual(compare_outcome('uncertain:adena','unclear',same,parse),'candidate_recovery')

    def test_invalid_kind_is_redacted_and_empty_archive_is_not_strict_pass(self):
        def change(name,data):
            if name!='manifest.json':return data
            manifest=json.loads(data);manifest['samples'][0]['kind']='uncertain:private arbitrary value'
            return json.dumps(manifest).encode()
        report=replay_archive(self.rewrite('kind.zip',change),tahoma=True)
        self.assertEqual(report['details'][0]['status'],'invalid_recorded_sample')
        self.assertIsNone(report['details'][0]['previous_kind'])
        self.assertNotIn('private arbitrary value',json.dumps(report))
        empty=self.root/'empty.zip'
        with zipfile.ZipFile(empty,'w') as archive:
            archive.writestr('manifest.json',json.dumps(dict(samples=[],version='0.63.49')))
        result=replay_archive(empty,tahoma=False)
        self.assertEqual(result['rows'],0)
        self.assertFalse(strict_ok(result))
