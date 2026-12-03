"""Evidence exports avoid redundant PNG compression and preserve prior files."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from ocr_evidence import OcrEvidence,png
from diagnostic_bundle import export_bundle
from evidence_snapshot import export_snapshot

class EvidenceExportIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.target=self.folder/'manual.zip'
        self.evidence=OcrEvidence()
        self.row=np.arange(12*100*3,dtype=np.uint16).astype(np.uint8).reshape(12,100,3)
        self.image=png(Image.fromarray(self.row))
        self.evidence.record(self.row,('item',),[(self.image,'test',None)],'uncertain:item','test')
        self.evidence.frame(self.row,None,12)

    def assert_archive(self,path,context):
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.getinfo('manifest.json').compress_type,zipfile.ZIP_DEFLATED)
            for name in ('row-01/raw.png','row-01/ocr-01.png'):
                self.assertEqual(archive.getinfo(name).compress_type,zipfile.ZIP_STORED)
                self.assertEqual(archive.read(name),self.image)
            self.assertEqual('latest-queued-chat.png' in archive.namelist(),context)
            if context:
                self.assertEqual(archive.getinfo('latest-queued-chat.png').compress_type,zipfile.ZIP_STORED)
            self.assertEqual(json.loads(archive.read('manifest.json'))['samples'][0]['text'],'test')

    def test_all_export_modes_preserve_images_and_compress_json(self):
        self.evidence.export(self.target,{})
        self.assert_archive(self.target,True)
        self.assert_archive(self.evidence.export_automatic(self.folder,{}),True)
        snapshot,_=export_snapshot(self.folder,5,self.evidence,None,{})
        self.assert_archive(snapshot,False)
        bundle,_=export_bundle(self.folder,self.evidence,None,{},dict(performance={}))
        self.assert_archive(bundle,True)

    def test_manual_write_failure_preserves_existing_export(self):
        self.evidence.export(self.target,{})
        before=self.target.read_bytes()
        def fail(archive,*args):
            archive.writestr('partial','incomplete')
            raise OSError('write failed')
        with patch.object(OcrEvidence,'write_entries',side_effect=fail):
            with self.assertRaisesRegex(OSError,'write failed'):
                self.evidence.export(self.target,{})
        self.assertEqual(self.target.read_bytes(),before)
        self.assertEqual(list(self.folder.iterdir()),[self.target])
        self.assertEqual(self.evidence.count(),(1,0))

    def test_failed_integrity_check_or_replace_preserves_existing_export(self):
        self.evidence.export(self.target,{})
        before=self.target.read_bytes()
        with patch('ocr_evidence.zipfile.ZipFile.testzip',return_value='row-01/raw.png'):
            with self.assertRaisesRegex(OSError,'integrity'):
                self.evidence.export(self.target,{})
        with patch('ocr_evidence.os.replace',side_effect=OSError('replace failed')):
            with self.assertRaisesRegex(OSError,'replace failed'):
                self.evidence.export(self.target,{})
        self.assertEqual(self.target.read_bytes(),before)
        self.assertEqual(list(self.folder.iterdir()),[self.target])

    def test_empty_manual_export_leaves_existing_file_unchanged(self):
        self.evidence.export(self.target,{})
        before=self.target.read_bytes()
        with self.assertRaisesRegex(ValueError,'No OCR evidence'):
            OcrEvidence().export(self.target,{})
        self.assertEqual(self.target.read_bytes(),before)
        self.assertEqual(list(self.folder.iterdir()),[self.target])
