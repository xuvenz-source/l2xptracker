"""Glyph masks only from v0.63.6 evidence; no chat background or player data."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_small_shot
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eNrtl0uKwzAQRO+SdRbVH8uts5gsgkb3v8JURxgcGGYTTxiCDBaSWt0uPQrZ3ja5XsLBSxobhbDluOg+heBcjM4jpqPbfJ9iioo0y05zj76EWQtmlSzoXbqEqzPOXI+qiBDlqHIiC2Yb4aFcHrGIujDOBzCLi7tnlrBgXylpwV19VYb4+OrhwrBXsZ41U9JdKCPvJdVVhILpzMitPXabBbl2yLCUwLA6NRpWdFgYvtSqoBnVqQSsuXmJVS8/I/MzkeGIDAMZBjI8I8MvyFJGS2RyBjIMZBjIcERW0HZkckAmA1nRy+26+XTaZzutv+o0vOC0ODht2bHZdNp02tln2tFpZZ5pz05bp9P+xmnrdNo/cxo+6Dvt6LQ6357z7fmGP4LbN2NJBzg='

def samples():
    for index,lo,hi in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((16,349,3),np.uint8)
        for bits,level in ((lo,230),(hi,250)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=9*135).reshape(9,135).astype(bool)
            row[3:12,20:155][mask]=(0,170,level)
        yield index,row

class SmallShotEvidenceTests(unittest.TestCase):
    def test_four_previously_uncertain_rows(self):
        for i,row in samples():
            if i not in (1,4,5,6):continue
            with self.subTest(row=i):
                self.assertTrue(recognise_small_shot(row))
                self.assertFalse(recognise_small_shot(np.zeros_like(row)))
                self.assertFalse(recognise_small_shot(row[:,23:]))
                changed=row.copy()
                # Delete a full character-region column, retaining other words.
                changed[:,32:36]=0
                self.assertFalse(recognise_small_shot(changed))
    def test_fallback_accepts_verified_rows_with_failed_text_reads(self):
        for i,row in samples():
            if i not in (1,4,5,6):continue
            with self.subTest(row=i),patch('tracker.single_ocr',side_effect=['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Ao Grade,']):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False)),[('template_line','Use Soulshot: No Grade.')])
