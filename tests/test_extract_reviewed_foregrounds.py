"""Fixture-generation roundtrip; no raw RGB or OCR claims in output."""
import base64,hashlib,io,tempfile,unittest,zipfile,zlib
from pathlib import Path
import numpy as np
from PIL import Image
from extract_reviewed_foregrounds import extract,extract_row
from test_compositional_item_engine import yellow_row
from test_reviewed_1053 import row


class ForegroundExtractionTests(unittest.TestCase):
    def test_all_retained_yellow_fixtures_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'evidence.zip'
            with zipfile.ZipFile(path,'w') as z:
                for i in (2,4,6,7,8):
                    png=io.BytesIO();Image.fromarray(yellow_row(i)).save(png,format='PNG')
                    z.writestr('row-%02d/raw.png'%i,png.getvalue())
                z.writestr('manifest.json','{"text":"untrusted OCR string"}')
            sha=hashlib.sha256(path.read_bytes()).hexdigest()
            report=extract(path,sha,[('row-%02d'%i,'adena') for i in (2,4,6,7,8)])
            self.assertEqual(len(report['rows']),5)
            for record in report['rows']:
                self.assertEqual((record['height'],record['width']),(12,211))
                for encoded,digest in zip(record['encoded'],record['sha256']):
                    self.assertEqual(hashlib.sha256(zlib.decompress(base64.b64decode(encoded,validate=True))).hexdigest(),digest)
            self.assertNotIn('untrusted OCR',str(report))
            self.assertNotIn(str(path),str(report))
            with self.assertRaisesRegex(ValueError,'digest mismatch'):
                extract(path,'0'*64,[('row-02','adena')])

    def test_green_profile_and_wrong_colour(self):
        stream=io.BytesIO()
        png=io.BytesIO();Image.fromarray(row(1)).save(png,format='PNG')
        with zipfile.ZipFile(stream,'w') as z:z.writestr('row-01/raw.png',png.getvalue())
        with zipfile.ZipFile(stream) as z:
            r=extract_row(z,'row-01','item')
            self.assertEqual((r['height'],r['width']),(9,157))
            with self.assertRaises(ValueError):extract_row(z,'row-01','adena')
            with self.assertRaises(ValueError):extract_row(z,'../row-01','item')

    def test_duplicate_members_and_clipping_rejected(self):
        stream=io.BytesIO();image=row(1);image[0,20]=(0,255,0)
        png=io.BytesIO();Image.fromarray(image).save(png,format='PNG')
        with zipfile.ZipFile(stream,'w') as z:
            z.writestr('row-01/raw.png',png.getvalue())
            z.writestr('row-02/raw.png',png.getvalue())
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                z.writestr('row-02/raw.png',png.getvalue())
        with zipfile.ZipFile(stream) as z:
            with self.assertRaises(ValueError):extract_row(z,'row-01','item')
            with self.assertRaisesRegex(ValueError,'duplicate'):extract_row(z,'row-02','item')
