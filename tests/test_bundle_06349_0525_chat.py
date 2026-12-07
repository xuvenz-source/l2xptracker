"""05:25 UTC 0.63.49 evidence: visually verified foreground pairs.

Training/replay cohort, not independent held-out accuracy. Reconstructed
RGB encodes the exact two native thresholds, not original OCR pixels.
"""
import base64
import json
import unittest
from unittest.mock import patch
import zlib
import numpy as np
from verified_rewards_06330 import recognise
from chat_native import colour_mask
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse

DATA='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'

def cases():
    for n,kind,lo,hi in json.loads(zlib.decompress(base64.b64decode(DATA))):
        masks=tuple(np.unpackbits(np.frombuffer(bytes.fromhex(x),np.uint8),count=16*345).reshape(16,345).astype(bool) for x in (lo,hi))
        low,high=masks
        row=np.zeros((16,345,3),np.uint8)
        row[low]=(235,0,235) if kind=='xp' else (0,170,230)
        row[high]=(245,0,245) if kind=='xp' else (0,170,250)
        line=('You have acquired 496 XP and 22 SP.' if n==1 else 'You have acquired 559 XP and 25 SP.') if kind=='xp' else ('Use Spiritshot: No Grade.' if n==13 else 'Use Blessed Spiritshot - No Grade.')
        yield n,kind,line,row,masks

class Bundle0525Tests(unittest.TestCase):
    def test_visually_verified_conflicts_recover_without_ocr(self):
        count=0
        for n,kind,line,row,masks in cases():
            if n>12:continue
            with self.subTest(row=n):
                for t,m in zip((235,245) if kind=='xp' else (230,250),masks):
                    np.testing.assert_array_equal(colour_mask(row,kind,t),m)
                self.assertEqual(parse(recognise(row,kind)),parse(line))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native control invoked OCR')) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(out),1)
                self.assertEqual(out[0][0],'template_line')
                self.assertEqual(parse(out[0][1]),parse(line))
                ocr.assert_not_called()
            count+=1
        self.assertEqual(count,12)

    def test_exact_witness_rejects_clipping_added_ink_and_mismatched_thresholds(self):
        count=0
        for n,kind,line,row,masks in cases():
            if n>12:continue
            low,high=masks
            for changed in (row.copy(),row.copy(),row.copy()):
                pass
            cropped=row.copy();cropped[-1]=0
            if low[-1].any():self.assertIsNone(recognise(cropped,kind))
            edge=row.copy();edge[0,20]=row[low][0]
            self.assertIsNone(recognise(edge,kind))
            extra=row.copy();extra[6,300]=row[low][0]
            self.assertIsNone(recognise(extra,kind))
            # Change only a high-threshold ink pixel; retain exact low mask.
            modified=row.copy();y,x=np.argwhere(high)[0]
            modified[y,x]=(235,0,235) if kind=='xp' else (0,170,230)
            self.assertIsNone(recognise(modified,kind))
            count+=1
        self.assertEqual(count,12)

    def test_native_xp_controls_and_ordinary_spiritshot_separation(self):
        for n,kind,line,row,masks in cases():
            if n<13:continue
            if kind=='shot':
                self.assertNotEqual(recognise(row,kind),'Use Blessed Spiritshot - No Grade.')
                continue
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native control invoked OCR')):
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(len(out),1)
            self.assertEqual(parse(out[0][1]),parse(line))
