import tempfile,json,zipfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from ocr_evidence import OcrEvidence
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS
from test_wrapped_sweeper import pair,PREFIX,TAIL,COMPLETE

class SweeperRetentionTests(unittest.TestCase):
    def test_independent_bounded_retention_and_source_identity(self):
        evidence=OcrEvidence();row=np.zeros((17,100,3),np.uint8)
        for n in range(1,7):
            evidence.record(row,('item',),[],'line',f'Guest has obtained {n} Stem by using sweeper.',
                            accepted_item=('Guest','Stem',n),sweeper=True)
            evidence.record(row,('item',),[],'uncertain:item',f'wrapped {n}',sweeper=True)
        for n in range(30):
            evidence.record(row,('item',),[],'line',f'ordinary {n}',accepted_item=('Guest','Stem',n))
            evidence.record(row,('xp',),[],'uncertain:xp',f'xp review {n}')
        self.assertEqual(evidence.count(),(16,12))
        with tempfile.TemporaryDirectory() as d:
            path=evidence.export_automatic(Path(d),{})
            with zipfile.ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                samples=json.loads(z.read('manifest.json'))['samples']
        swept=[x for x in samples if x.get('sample_class')=='accepted_ocr_sweeper']
        self.assertEqual([x['text'] for x in swept],[f'Guest has obtained {n} Stem by using sweeper.' for n in range(3,7)])
        self.assertEqual([x['text'] for x in samples if x.get('sample_class')=='sweeper_review'],[f'wrapped {n}' for n in range(3,7)])
        self.assertEqual(len([x for x in samples if x.get('sample_class')=='accepted_ocr_item']),8)

    def test_wrapped_replay_exports_explicit_row_count(self):
        evidence=OcrEvidence()
        with patch('tracker.single_ocr',side_effect=[PREFIX]*3+[TAIL]*3):
            self.assertEqual(list(configured_ocr_rows(pair(),CUSTOM_COLOURS,evidence=evidence)),[('line',COMPLETE)])
        with tempfile.TemporaryDirectory() as d:
            path=evidence.export_automatic(Path(d),{})
            with zipfile.ZipFile(path) as z:
                sample=json.loads(z.read('manifest.json'))['samples'][0]
        self.assertEqual(sample['sample_class'],'accepted_ocr_sweeper')
        self.assertEqual(sample['physical_rows'],2)
        self.assertEqual(len(sample['passes']),6)
        self.assertEqual(sample['row_shape'],[34,345,3])
        self.assertEqual([(p['physical_row'],p['attempt']) for p in sample['passes']],[(r,a) for r in (1,2) for a in (1,2,3)])

    def test_failed_pass_retains_physical_row_and_attempt_identity(self):
        evidence=OcrEvidence()
        with patch('tracker.single_ocr',side_effect=[RuntimeError('timeout'),PREFIX,PREFIX,TAIL,TAIL,TAIL]):
            result=list(configured_ocr_rows(pair(),CUSTOM_COLOURS,evidence=evidence))
        self.assertEqual(result[0][0],'uncertain:item')
        with tempfile.TemporaryDirectory() as d:
            path=evidence.export_automatic(Path(d),{})
            with zipfile.ZipFile(path) as z:
                sample=json.loads(z.read('manifest.json'))['samples'][0]
        self.assertEqual(sample['sample_class'],'sweeper_review')
        self.assertEqual(sample['failed_attempts'],[dict(physical_row=1,attempt=1,reason='ocr_error')])
        self.assertEqual([(p['physical_row'],p['attempt']) for p in sample['passes']],[(1,2),(1,3),(2,1),(2,2),(2,3)])
